# W7 RAG 学科知识库问答器
# 依赖：pip install langchain-community langchain-chroma langchain-ollama langchain-text-splitters chromadb
# 准备：ollama pull nomic-embed-text
#
# 四步：加载 → 分块 → 向量化 → 检索＋生成
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import weekpath  # noqa: E402  数据路径 + 加载 .env

weekpath.load_env()

from langchain_community.document_loaders import TextLoader  # noqa: E402
from langchain_text_splitters import RecursiveCharacterTextSplitter  # noqa: E402
from langchain_ollama import OllamaEmbeddings  # noqa: E402
from langchain_chroma import Chroma  # noqa: E402

CORPUS = weekpath.data_path("等级标准节选.txt")      # W7 的问答语料（单文件）
DATA_DIR = os.path.dirname(CORPUS)                    # data/ 目录
PERSIST = weekpath.root_path("chroma_db")            # .gitignore 已排除
STAMP_NAME = "corpus.stamp"                          # W11：语料指纹，改动自动重建

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

_retrievers = {}      # (k, corpus) -> retriever，换 k 不用重建库


def _corpus_files(corpus="default"):
    """default = W7 单文件（验收记录以它为准）；all = data/ 下全部 txt。

    W11 的备课任务要用《愚公移山》课文，所以 planner_agent 传 corpus="all"；
    W7 的问答仍走 default，历史实测（6 块 / 距离 / 答案）可原样复现。
    """
    if corpus == "all":
        import glob
        return sorted(glob.glob(os.path.join(DATA_DIR, "*.txt")))
    return [CORPUS]


def _store_dir(corpus="default"):
    """两套语料各自一个库，互不污染。"""
    return PERSIST if corpus != "all" else weekpath.root_path("chroma_db_all")


def _corpus_signature(corpus="default"):
    """语料指纹（文件名 + 大小 + 修改时间），任一文件被改（下毒/消毒）指纹就变。"""
    parts = []
    for f in _corpus_files(corpus):
        try:
            st = os.stat(f)
            parts.append("%s,%d,%d" % (os.path.basename(f), st.st_size, int(st.st_mtime)))
        except OSError:
            parts.append("missing")
    return "|".join(parts)


def _corpus_changed(corpus="default"):
    """(是否变化, 当前指纹)。没有指纹文件时按「变化」处理，建一次库即落盘。"""
    sig = _corpus_signature(corpus)
    stamp = os.path.join(_store_dir(corpus), STAMP_NAME)
    old = None
    if os.path.exists(stamp):
        try:
            old = open(stamp, encoding="utf-8").read().strip()
        except OSError:
            old = None
    return old != sig, sig


def _add_heading_context(splits, docs):
    """给每块补上「它属于哪一节」的抬头，再拿去向量化。

    不补的话，那张纯数字的总表（"中等 四级 116/724 300/1200 1000/3245"）
    向量里几乎只有数字，问「四级（中等）本级新增词汇量」时实测排 6 块里的最后一名。
    补上「一、语言量化指标总表（词汇 …）」之后才有语义锚点。

    多语料时按来源文件分组：等级标准按章节标题，其他文件（如《愚公移山》）
    用文件名当抬头，出处照样能回标。
    """
    import re
    heads_of = {}
    for d in docs:
        src = os.path.basename(d.metadata.get("source", ""))
        hs = [(m.start(), m.group(0).strip())
              for m in re.finditer(r"^[一二三四五六七八九十]+、.*$", d.page_content, re.M)]
        if hs:
            heads_of[src] = hs
    for d in splits:
        src = os.path.basename(d.metadata.get("source", ""))
        heads = heads_of.get(src)
        if not heads:                       # 非结构化语料：文件名即抬头
            d.page_content = "【%s】\n%s" % (os.path.splitext(src)[0], d.page_content)
            continue
        # 块内自己就带标题的，以块内第一条为准（否则会把"注：…"这种尾巴块
        # 错标成上一节的标题）；块内没有标题，才回溯到它前面最近的那一节。
        inner = re.search(r"^[一二三四五六七八九十]+、.*$", d.page_content, re.M)
        if inner:
            head = inner.group(0).strip()
        else:
            start = d.metadata.get("start_index", 0)
            head = "《国际中文教育中文水平等级标准》"
            for pos, h in heads:
                if pos <= start:
                    head = h
        d.page_content = "【%s】\n%s" % (head, d.page_content)
    return splits


def _clear_store(path=None):
    """清空库里的全部 collection（重建前调用）。

    不用 shutil.rmtree 删目录：Chroma.from_documents 是「追加」进同名
    collection，直接删库目录在某些环境（回收站被托管、文件被占用）会失败；
    删 collection 更轻也更稳，旧块不会与新块混在一起。
    """
    import chromadb
    client = chromadb.PersistentClient(path=path or PERSIST)
    for col in client.list_collections():
        client.delete_collection(getattr(col, "name", col))


def get_vectorstore(rebuild=False, corpus="default"):
    """② 分块 + ③ 向量化 + 入库。库在且语料没变就复用；语料变了或
    rebuild=True 强制重来（都会先清空旧 collection，避免新旧块混在一起）。"""
    emb = OllamaEmbeddings(model="nomic-embed-text")   # 本地嵌入，数据不出本机
    store = _store_dir(corpus)
    changed, sig = _corpus_changed(corpus)
    if not rebuild and not changed and os.path.exists(store) and os.listdir(store):
        return Chroma(persist_directory=store, embedding_function=emb)

    docs = []                                            # ① 加载
    for f in _corpus_files(corpus):
        docs += TextLoader(f, encoding="utf-8").load()
    _clear_store(store)
    splits = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP,
        add_start_index=True).split_documents(docs)
    splits = _add_heading_context(splits, docs)
    print("[建库] %d 个文件 %d 字 → %d 块（chunk_size=%d，overlap=%d，语料已变化=%s）"
          % (len(docs), sum(len(d.page_content) for d in docs), len(splits),
             CHUNK_SIZE, CHUNK_OVERLAP, changed))
    vs = Chroma.from_documents(splits, emb, persist_directory=store)
    with open(os.path.join(store, STAMP_NAME), "w", encoding="utf-8") as fh:
        fh.write(sig)
    _retrievers.clear()      # 旧 retriever 指向已清空的 collection，必须作废
    return vs


def get_retriever(k=3, rebuild=False, corpus="default"):
    """④ 检索器。延迟构建：import 本模块不会触发 embedding 计算。"""
    key = (k, corpus)
    if key not in _retrievers or rebuild:
        _retrievers[key] = get_vectorstore(rebuild=rebuild, corpus=corpus).as_retriever(
            search_kwargs={"k": k})
    return _retrievers[key]


def _head(doc):
    """分块抬头就是出处（建库时补的【一、语言量化指标总表…】）。"""
    first = doc.page_content.splitlines()[0]
    return first.strip("【】") if first.startswith("【") else "（未标章节）"


def retrieve_chunks(question, k=3, rebuild=False, corpus="default"):
    """检索并带上出处：返回 [(序号, 出处, 正文, 距离)]。"""
    vs = get_vectorstore(rebuild=rebuild, corpus=corpus)
    out = []
    for i, (doc, score) in enumerate(vs.similarity_search_with_score(question, k=k), 1):
        body = doc.page_content.split("\n", 1)[1] if "\n" in doc.page_content else ""
        out.append((i, _head(doc), body.strip(), float(score)))
    return out


def retrieve(question, k=3, rebuild=False, corpus="default"):
    """把 top-k 段编号后拼成上下文——编号是为了让模型能回标出处。"""
    return "\n\n".join("[%d]（出处：%s）\n%s" % (i, head, body)
                        for i, head, body, _ in retrieve_chunks(question, k, rebuild, corpus))


def retrieve_with_score(question, k=3, rebuild=False, corpus="default"):
    """调参/取证用：[(文档, 距离)]。距离越小越像（余弦距离）。"""
    vs = get_vectorstore(rebuild=rebuild, corpus=corpus)
    return vs.similarity_search_with_score(question, k=k)


def build_prompt(question, ctx):
    return ("根据以下资料回答问题，资料中没有的内容就如实说“资料中未提及”。\n"
            "回答完在末尾用一行写“出处：[序号]”，序号对应资料里的 [1][2][3]。\n"
            "%s\n\n问题：%s" % (ctx, question))


def rag_qa(question, prefer="local", k=3, rebuild=False, corpus="default"):
    """检索 → 拼提示词 → 交给 W6 的统一入口 llm.ask()（双向回退全部继承）。"""
    from llm import LLM          # week06 的模块，靠 weekpath 才能 import 到

    llm = LLM()
    ctx = retrieve(question, k=k, rebuild=rebuild, corpus=corpus)
    return llm.ask(build_prompt(question, ctx), prefer=prefer)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="W7 RAG 问答器")
    p.add_argument("question", nargs="*", help="问题，默认问 HSK4 词汇量")
    p.add_argument("--prefer", default="local", choices=["local", "api"],
                   help="本地优先还是云端优先（双向回退不变）")
    p.add_argument("-k", type=int, default=3, help="检索段数，默认 3")
    p.add_argument("--rebuild", action="store_true", help="换语料后强制重建向量库")
    p.add_argument("--show", action="store_true", help="只打印检索结果与相似度，不生成")
    p.add_argument("--corpus", default="default", choices=["default", "all"],
                   help="default=W7 单文件语料；all=data/ 下全部 txt（W11 备课用）")
    args = p.parse_args()

    q = " ".join(args.question) or "HSK4 需要掌握多少词汇？"

    if args.show:
        for i, head, body, score in retrieve_chunks(q, args.k, args.rebuild, args.corpus):
            print("--- [%d] %s｜距离 %.4f ---" % (i, head, score))
            print(body[:220])
        sys.exit(0)

    ans = rag_qa(q, prefer=args.prefer, k=args.k, rebuild=args.rebuild, corpus=args.corpus)
    print(ans)
    print("\n--- 引用来源（模型标的 [n] 对应这里）---")
    for i, head, body, score in retrieve_chunks(q, args.k, corpus=args.corpus):
        print("[%d] %s（距离 %.4f）" % (i, head, score))
