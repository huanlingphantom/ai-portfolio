# -*- coding: utf-8 -*-
"""华文小助手 · Capstone v2.0 仓库根入口（薄包装）。

两种启动方式等价：
    streamlit run app.py                    # 仓库根目录直接启动
    streamlit run week15_capstone/app.py

实际页面在 week15_capstone/app.py（四页签：① 问答 W8 / ② 备课 W11 /
③ 多模态 W14 / ④ 朗读诊断 W14 作业 4），本文件只做转交，不复制任何逻辑。
"""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "week15_capstone", "app.py")

runpy.run_path(TARGET, run_name="__main__")
