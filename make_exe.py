#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_exe — 拖拽式 py → exe 转换器（Python 3 / PyInstaller 现代版）
================================================================
用法（三种都行）：
  1) 直接把 .py 文件拖到本脚本（或拖到 一键转exe.bat）上，松手即可；
  2) 命令行：python make_exe.py 你的脚本.py
  3) 双击运行后按提示输入文件路径（可一次输入多个，空格分隔）

常用参数：
  --onefile          打包成单个 exe（默认）
  --onedir           打包成文件夹（启动更快、体积分布更合理）
  --windowed         不带黑色控制台窗口（做 GUI 程序时用）
  --console          保留控制台（默认，命令行程序用）
  --icon app.ico     指定图标（Windows 需 .ico）
  --name 名字        输出文件名（默认与脚本同名）
  --add-data "a;b"   附带资源目录/文件（Windows 用分号；可多次写）
  --keep             保留 build / dist / spec 中间文件
  --outdir 目录      把 exe 输出到指定目录（默认放在源脚本同级）

特点：
  * 不污染源码目录：中间文件放临时目录，转完自动清理；
  * 自动检测并安装/升级 PyInstaller；
  * 中文路径、带空格路径都能处理；
  * 转换失败会打印完整的 PyInstaller 报错，不吞信息。
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

IS_WIN = platform.system() == "Windows"


# ------------------------------------------------------------------ 环境

def ensure_pyinstaller():
    """确保 PyInstaller 可用，返回调用它的方式（list 形式）。"""
    def usable():
        try:
            p = subprocess.run([sys.executable, "-m", "PyInstaller", "--version"],
                               capture_output=True, text=True)
            return p.returncode == 0, p.stdout.strip()
        except Exception:       # noqa: BLE001
            return False, ""

    ok, ver = usable()
    if ok:
        print(f"  PyInstaller 已就绪：v{ver}")
        return

    print("  未检测到 PyInstaller，正在安装 …")
    for cmd in ([sys.executable, "-m", "pip", "install", "-U", "pyinstaller"],
                [sys.executable, "-m", "pip", "install", "-U", "pyinstaller",
                 "--index-url", "https://pypi.tuna.tsinghua.edu.cn/simple"]):
        p = subprocess.run(cmd)
        if p.returncode == 0 and usable()[0]:
            print(f"  安装完成：v{usable()[1]}")
            return
        print("  安装失败，尝试备用源 …")
    print("[×] PyInstaller 安装失败，请手动执行： pip install pyinstaller")
    sys.exit(1)


# ------------------------------------------------------------------ 打包

def build_one(pyfile, args):
    pyfile = pyfile.strip().strip('"').strip("'")
    if not os.path.isfile(pyfile):
        print(f"[×] 找不到文件：{pyfile}")
        return None

    src = os.path.abspath(pyfile)
    stem = os.path.splitext(os.path.basename(src))[0]
    name = args.name or stem
    print(f"\n{'=' * 60}\n开始转换：{os.path.basename(src)}\n{'=' * 60}")

    tmp = tempfile.mkdtemp(prefix="py2exe_")
    dist = os.path.join(tmp, "dist")
    build = os.path.join(tmp, "build")
    spec = os.path.join(tmp, "spec")

    cmd = [sys.executable, "-m", "PyInstaller",
           "--noconfirm", "--clean",
           "--name", name,
           "--distpath", dist, "--workpath", build, "--specpath", spec]

    cmd.append("--onedir" if args.onedir else "--onefile")
    cmd.append("--console" if (args.console or not args.windowed) else "--windowed")
    if args.icon:
        if not os.path.isfile(args.icon.strip('"')):
            print(f"  [!] 图标不存在，忽略：{args.icon}")
        else:
            cmd += ["--icon", args.icon.strip('"')]
    for d in (args.add_data or []):
        cmd += ["--add-data", d]
    cmd.append(src)

    print("  执行: " + " ".join(cmd[2:]) + "\n")
    t0 = time.perf_counter()
    p = subprocess.run(cmd)
    cost = time.perf_counter() - t0

    try:
        if p.returncode != 0:
            print(f"[×] 转换失败（退出码 {p.returncode}），请查看上面的报错。")
            return None

        exe_name = name + (".exe" if IS_WIN else "")
        out_dir = args.outdir or os.path.dirname(src)
        if args.onedir:
            src_dir = os.path.join(dist, name)
            dst = os.path.join(out_dir, name + "_app")
            if os.path.exists(dst) and not args.keep:
                shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(src_dir, dst, dirs_exist_ok=True)
            result = dst
            size = sum(os.path.getsize(os.path.join(r, f))
                       for r, _, fs in os.walk(dst) for f in fs)
        else:
            src_exe = os.path.join(dist, exe_name)
            result = os.path.join(out_dir, exe_name)
            if os.path.abspath(result) == os.path.abspath(src_exe):
                result = src_exe
            shutil.copy2(src_exe, result)
            size = os.path.getsize(result)

        print(f"\n[√] 转换成功（{cost:.1f}s）：{result}")
        print(f"    体积：{size / 1024 / 1024:.1f} MB")
        if IS_WIN:
            print("    该 exe 可在没装 Python 的 Windows 上直接运行。")
        if not args.onedir:
            print("    首次启动会稍慢（单文件模式要自解压，属正常现象）。")
        return result
    finally:
        if args.keep:
            print(f"    中间文件保留在：{tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ 入口

def main():
    ap = argparse.ArgumentParser(description="拖拽式 py → exe 转换器",
                                 add_help=True)
    ap.add_argument("files", nargs="*", help="要转换的 .py 文件（可多个）")
    ap.add_argument("--onefile", action="store_true", help="单文件模式（默认）")
    ap.add_argument("--onedir", action="store_true", help="文件夹模式（启动更快）")
    ap.add_argument("--windowed", action="store_true", help="不带控制台窗口（GUI 用）")
    ap.add_argument("--console", action="store_true", help="保留控制台（默认）")
    ap.add_argument("--icon", help="图标文件（.ico）")
    ap.add_argument("--name", help="输出文件名")
    ap.add_argument("--add-data", action="append", metavar='"源;目标"',
                    help="附带资源，可多次写")
    ap.add_argument("--keep", action="store_true", help="保留中间文件")
    ap.add_argument("--outdir", help="输出目录（默认源码同级）")
    args = ap.parse_args()

    if getattr(sys, "frozen", False):
        print("请把 .py 文件拖到本程序上，而不是运行本程序自身。")
        return

    print("=" * 60)
    print(" py → exe 转换器  |  Python", platform.python_version(),
          "|", platform.system())
    print("=" * 60)

    files = [f for f in args.files if f.strip()]
    if not files:
        if IS_WIN and len(sys.argv) == 1:
            print("\n请把要转换的 .py 文件拖到本窗口/或拖到程序图标上。")
            try:
                raw = input("也可以直接输入文件路径（多个用空格隔开）：").strip()
            except (EOFError, KeyboardInterrupt):
                raw = ""
            files = [x for x in raw.replace('"', "").split() if x]
        if not files:
            print("没有收到文件，退出。")
            return

    ensure_pyinstaller()

    results = []
    for f in files:
        r = build_one(f, args)
        if r:
            results.append(r)

    print("\n" + "=" * 60)
    if results:
        print(f"共完成 {len(results)} 个：")
        for r in results:
            print("  · " + r)
    else:
        print("没有任何文件转换成功。")
    print("=" * 60)
    if IS_WIN and getattr(sys, "frozen", False) is False:
        try:
            input("\n按回车键退出…")
        except (EOFError, KeyboardInterrupt):
            pass


if __name__ == "__main__":
    main()
#（注：内容由AI生成）
