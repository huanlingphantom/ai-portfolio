// subject_game.html 的逻辑自测（不经浏览器，用最小 DOM stub 直接跑 check()）
// 运行：node week13_小游戏/_selftest.js
// 目的：证明四道关卡、计分、尾字接力、情绪标签→表情切换、降级路径都按预期工作。

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const file = path.join(__dirname, "subject_game.html");
const html = fs.readFileSync(file, "utf8");
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) {
  console.error("FAIL: 找不到 <script> 段");
  process.exit(1);
}

// ---- 最小 DOM stub ----
const els = {};
function el(id) {
  if (!els[id]) {
    els[id] = { id, innerText: "", value: "", src: "", style: {}, onerror: null };
  }
  return els[id];
}
const ctx = {
  document: { getElementById: el },
  window: {},
  console,
};
vm.createContext(ctx);
// 末尾追加一个状态读取钩子（let 变量在脚本作用域里，外面取不到）
vm.runInContext(m[1] + "\nglobalThis.__state = () => ({last, score, used: used.slice()});", ctx);

function play(input) {
  el("ans").value = input;
  ctx.check();
  return {
    tip: el("tip").innerText,
    face: String(el("face").src).split("/").pop(),
    bubble: el("bubble").innerText,
    score: el("score").innerText,
    box: el("box").innerText,
    state: ctx.__state(),
  };
}

let pass = 0;
let fail = 0;
function check(name, cond, detail) {
  if (cond) {
    pass++;
    console.log("  PASS  " + name);
  } else {
    fail++;
    console.log("  FAIL  " + name + (detail ? "  << " + detail : ""));
  }
}

console.log("=== 第 1 关：空输入 ===");
let r = play("");
check("提示语为「请输入一个成语」", r.tip === "请输入一个成语", r.tip);
check("表情切到 explain（讲解）", r.face === "explain.svg", r.face);
check("气泡说明该怎么接", r.bubble.includes("还没输入"), r.bubble);
check("不计分", r.state.score === 0, String(r.state.score));

console.log("=== 第 2 关：短词（3 字）===");
r = play("山水人");
check("提示语为「成语一般为 4 个字，请检查」", r.tip === "成语一般为 4 个字，请检查", r.tip);
check("表情为 explain", r.face === "explain.svg", r.face);
check("气泡说出实际字数 3", r.bubble.includes("只有 3 个字"), r.bubble);

console.log("=== 第 4 关：首字不对（先测，不消耗词）===");
r = play("一心一意");
check("提示语含「首字应为「山」」", r.tip.includes("首字应为「山」"), r.tip);
check("表情切到 correct（纠错）", r.face === "correct.svg", r.face);
check("气泡给出可用例子「山清水秀」", r.bubble.includes("山清水秀"), r.bubble);
check("尾字未变（仍为山）", r.state.last === "山", r.state.last);

console.log("=== 答对：计分 + 尾字接力 + 鼓励表情 ===");
r = play("山清水秀");
check("提示语为「✓ 接对了！」", r.tip === "✓ 接对了！", r.tip);
check("得分 10", r.state.score === 10, String(r.state.score));
check("尾字接力为「秀」", r.state.last === "秀", r.state.last);
check("当前成语更新为「山清水秀」", r.box === "山清水秀", r.box);
check("表情切到 encourage（鼓励）", r.face === "encourage.svg", r.face);
check("气泡说出尾字「秀」", r.bubble.includes("尾字是「秀」"), r.bubble);
check("输入框已清空", els.ans.value === "", els.ans.value);

console.log("=== 第 3 关：重复成语 ===");
r = play("山清水秀");
check("提示语为「这个成语已经用过啦，换一个」", r.tip === "这个成语已经用过啦，换一个", r.tip);
check("表情为 explain", r.face === "explain.svg", r.face);
check("重复不加分", r.state.score === 10, String(r.state.score));

console.log("=== 同音尾字：无样例时给通用提示 ===");
r = play("秀色可餐");
check("可接（首字=秀）", r.state.score === 20, String(r.state.score));
check("尾字变为「餐」", r.state.last === "餐", r.state.last);
r = play("一一对应");
check("无样例时气泡含通用提示", r.bubble.includes("四字成语是以「餐」开头的"), r.bubble);

console.log("=== 降级路径：图片加载失败 ===");
els.face.onerror && els.face.onerror();
check("图片被隐藏", el("face").style.display === "none", el("face").style.display);
check("气泡标注已降级", el("bubble").innerText.includes("已降级为文字气泡"), el("bubble").innerText);

console.log("=== 总计 ===");
console.log("通过 " + pass + " 项，失败 " + fail + " 项");
process.exit(fail === 0 ? 0 : 1);
