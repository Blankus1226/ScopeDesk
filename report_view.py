"""Report dialog independent of a live scope or model."""
import os
from pathlib import Path
from queue import Queue
from threading import Thread
import tkinter as tk
from tkinter import ttk, filedialog

from reports import FORMATS, Report, export, read_record
from speech_panel import FG, GREEN, RED


def show(app, folder):
    w = app.assistant.window('实验报告', 610, 470)
    if not w:
        return
    p = app.p
    def row(title=''):
        frame = app.frame(w)
        frame.pack(fill='x', padx=p(22), pady=(p(11), 0))
        if title:
            app.label(frame, title, 13, width=10, anchor='w').pack(side='left')
        return frame

    app.label(row(), '实验报告', 19, FG, True).pack(side='left')
    app.label(row(), '选择 F7 记录。可添加同一通道的基准，对比原屏、读数和相对误差。', 13).pack(side='left')
    def entry(title, initial=''):
        var = tk.StringVar(w, initial)
        ttk.Entry(row(title), textvariable=var, style='Scope.TEntry', font=app.font(14)).pack(fill='x', expand=True)
        return var
    name = entry('实验名称', '示波器测量')
    conditions = entry('实验条件')
    notes = entry('备注')
    paths = {}
    try:
        if folder.is_dir():
            paths = {d.name: d for d in sorted(folder.iterdir(), reverse=True)
                     if (d / '测量.csv').is_file() and (d / '屏幕.png').is_file()}
    except OSError:
        pass

    def choose(title, initial):
        r = row(title)
        var = tk.StringVar(w, initial)
        menu = ttk.Combobox(r, state='readonly', values=['', *paths], textvariable=var,
                            font=app.font(13))
        menu.pack(side='left', fill='x', expand=True)
        def browse():
            path = filedialog.askdirectory(parent=w, title='选择含测量.csv 和屏幕.png 的记录目录',
                                           initialdir=folder if folder.is_dir() else Path.home())
            if path:
                paths[path] = Path(path)
                menu.configure(values=['', *paths])
                var.set(path)
        app.button(r, '浏览', browse, control=False).pack(side='right', padx=(p(8), 0))
        return var

    current = choose('当前记录', next(iter(paths), ''))
    ref = choose('基准（可选）', '')
    r = row('导出格式')
    formats = {}
    for key in FORMATS:
        flag = formats[key] = tk.BooleanVar(w, True)
        tk.Checkbutton(r, text=key, variable=flag, bg=r['bg'], fg=FG, selectcolor=r['bg'],
                       font=app.font(13)).pack(side='left', padx=p(9))
    destination = folder.parent / '实验报告'
    app.label(row(), '保存位置    ' + str(destination), 12, wraplength=p(550),
              justify='left').pack(side='left')
    status = app.label(row(), '没有记录时，请先按 F7 保存，或浏览已有记录。', 13,
                       wraplength=p(550), justify='left')
    status.pack(side='left')
    results = Queue()

    def generate(args, source, baseline, selected):
        try:
            report = Report(*args, read_record(source), read_record(baseline) if baseline else None)
            results.put((export(report, destination, selected), None))
        except Exception as exc:
            results.put((None, str(exc)))

    def finish():
        if results.empty():
            w.after(100, finish)
            return
        path, error = results.get()
        save.config(state='normal')
        if error is not None:
            status.config(text='导出失败  ' + error, fg=RED)
        else:
            status.config(text='已保存  ' + path.name, fg=GREEN)
            open_dir.config(state='normal', command=lambda: os.startfile(path))

    def start():
        if not current.get() or not name.get().strip():
            status.config(text='请填写实验名称并选择当前记录。', fg=RED)
            return
        selected = [key for key, flag in formats.items() if flag.get()]
        args = (name.get().strip(), conditions.get().strip(), notes.get().strip())
        save.config(state='disabled')
        open_dir.config(state='disabled')
        status.config(text='正在生成报告…', fg=GREEN)
        Thread(target=generate, args=(args, paths[current.get()], paths.get(ref.get()), selected),
               daemon=False).start()
        w.after(100, finish)

    foot = row()
    save = app.button(foot, '生成报告', start, color=GREEN, control=False)
    save.pack(side='right')
    open_dir = app.button(foot, '打开导出目录', None, control=False)
    open_dir.config(state='disabled')
    open_dir.pack(side='left')
