import datetime as dt
import json
import queue
import threading
import subprocess
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from ai_client import PRESETS, chat, validate

DB = Path(__file__).with_name('butler.sqlite3')
CONFIG = Path(__file__).with_name('ai_config.json')


class Butler:
    def __init__(self, root):
        self.root = root
        self.config = {}
        try:
            self.config = json.loads(CONFIG.read_text(encoding='utf-8'))
            if not isinstance(self.config, dict):
                self.config = {}
        except (OSError, ValueError):
            pass
        self.api_key = ''
        self.history = []
        self.results = queue.Queue()
        self.busy = False
        self.voice_process = None
        self.voice_results = queue.Queue()
        self.auto_speak = tk.BooleanVar(master=root, value=False)
        root.title('AI 管家 · 本地原型')
        root.geometry('1120x700')
        root.minsize(900, 520)
        self.db = sqlite3.connect(DB)
        self.db.execute('CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, scheduled TEXT NOT NULL, status TEXT NOT NULL DEFAULT "待完成", reminded INTEGER NOT NULL DEFAULT 0)')
        self.db.commit()
        self.build_view()
        self.refresh()
        root.after(1000, self.check)
        root.after(100, self.poll_ai)
        root.protocol('WM_DELETE_WINDOW', self.close)

    def build_view(self):
        root = self.root
        root.configure(bg='#e9eef5')
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('TButton', bordercolor='#25455f')
        style.configure('Console.TButton', background='#dce8f3', foreground='#243e55',
                        bordercolor='#9cb5ca')
        style.map('Console.TButton', background=[('active', '#cbdced')])
        style.configure('Console.TEntry', fieldbackground='#ffffff', foreground='#20364c',
                        insertcolor='#00637a', bordercolor='#749bb8', padding=8)
        style.configure('TButton', padding=(12, 7), font=('Microsoft YaHei UI', 9))
        style.configure('Accent.TButton', background='#316185', foreground='white')
        style.map('Accent.TButton', background=[('active', '#24506f'), ('disabled', '#687e91')])
        style.configure('Treeview', rowheight=35, font=('Microsoft YaHei UI', 10),
                        background='#edf3fa', fieldbackground='#edf3fa', foreground='#20364c')
        style.configure('Treeview.Heading', padding=8, background='#dce8f3', foreground='#254760')
        style.map('Treeview', background=[('selected', '#316185')], foreground=[('selected', 'white')])
        header = tk.Frame(root, bg='#f8fbff', padx=24, pady=16)
        header.pack(fill='x')
        tk.Label(header, text='我的管家', bg='#f8fbff', fg='#20364c',
                 font=('Microsoft YaHei UI', 22, 'bold')).pack(side='left')
        ttk.Button(header, text='AI 接口设置', command=self.settings, style='Console.TButton').pack(side='right')
        self.ai_status = tk.Label(header, bg='#f8fbff', fg='#4a667e',
                                  text='AI · ' + self.config.get('provider', '尚未配置'))
        self.ai_status.pack(side='right', padx=16)
        tk.Frame(root, bg='#82afcc', height=2).pack(fill='x')
        body = tk.Frame(root, bg='#e9eef5')
        body.pack(fill='both', expand=True, padx=20, pady=20)
        left = tk.Frame(body, bg='#f9fbfe', padx=16, pady=16, highlightbackground='#b7c9db', highlightthickness=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 14))
        right = tk.Frame(body, bg='#f9fbfe', padx=16, pady=16, highlightbackground='#b7c9db', highlightthickness=1)
        right.grid(row=0, column=1, sticky='nsew')
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        for panel, title in [(left, '任务清单'), (right, '管家对话')]:
            heading = tk.Label(panel, text=title, bg='#f9fbfe', fg='#223e5b',
                     font=('Microsoft YaHei UI', 15, 'bold'))
            heading.configure(padx=10, pady=5, bg='#dce8f3')
            if panel is right:
                heading.grid(row=0, column=0, sticky='w', pady=(0, 14))
            else:
                heading.pack(anchor='w', pady=(0, 14))
        self.table = ttk.Treeview(left, columns=('title', 'time', 'status'),
                                  show='headings', selectmode='browse')
        for key, title, width in [('title', '任务', 152), ('time', '提醒时间', 140), ('status', '状态', 75)]:
            self.table.heading(key, text=title)
            self.table.column(key, width=width)
        self.table.bind('<Double-1>', lambda event: self.edit_time() if self.table.identify_row(event.y) else None)
        bar = tk.Frame(left, bg='#f9fbfe')
        bar.pack(side='bottom', fill='x', pady=(12, 0))
        for label, action in [('新增', self.add), ('完成', self.complete),
                              ('推迟 10 分钟', self.snooze), ('删除', self.delete_task)]:
            self.console_button(bar, label, action).pack(side='left', padx=(0, 4))
        ttk.Button(left, text='设置提醒时间', command=self.edit_time, style='Console.TButton').pack(side='bottom', anchor='w', pady=(6, 0))
        self.table.pack(fill='both', expand=True)
        transcript = tk.Frame(right, bg='#f9fbfe')
        transcript.grid(row=1, column=0, sticky='nsew')
        self.log = tk.Text(transcript, width=1, height=1, state='disabled', wrap='word', relief='flat',
                           bg='#edf3fa', fg='#20364c', padx=16, pady=14, spacing3=9,
                           font=('Microsoft YaHei UI', 11))
        scroll = ttk.Scrollbar(transcript, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.log.pack(side='left', fill='both', expand=True)
        self.log.tag_config('user', foreground='#00637a')
        self.log.tag_config('system', foreground='#536a81')
        chatbar = tk.Frame(right, bg='#dce8f3', padx=9, pady=8,
                           highlightbackground='#9cb5ca', highlightthickness=1)
        chatbar.grid(row=3, column=0, sticky='ew', pady=(4, 0))
        chatbar.columnconfigure(0, weight=1)
        tk.Label(right, text='输入消息 · Enter 发送', bg='#f9fbfe', fg='#4c6580').grid(
            row=2, column=0, sticky='w', pady=(12, 0))
        self.input = ttk.Entry(chatbar, style='Console.TEntry', width=12, font=('Microsoft YaHei UI', 11))
        self.input.grid(row=0, column=0, sticky='ew')
        root.after_idle(self.input.focus_set)
        self.input.bind('<Return>', lambda event: self.send())
        self.send_button = self.console_button(chatbar, '发送', self.send, primary=True)
        self.send_button.grid(row=0, column=1, padx=8)
        self.clear_button = ttk.Button(chatbar, text='新对话', command=self.clear_chat, style='Console.TButton')
        self.clear_button.grid(row=0, column=2)
        voicebar = tk.Frame(right, bg='#f9fbfe')
        voicebar.grid(row=4, column=0, sticky='ew', pady=(8, 0))
        self.voice_button = ttk.Button(voicebar, text='语音输入', command=self.toggle_voice,
                                       style='Console.TButton')
        self.voice_button.pack(side='left')
        ttk.Checkbutton(voicebar, text='朗读回复', variable=self.auto_speak).pack(side='left', padx=10)
        self.voice_status = ttk.Label(voicebar, text='识别后可编辑再发送')
        self.voice_status.pack(side='left')
        self.say('管家：试试说「明天晚上八点提醒我交报告」，或直接和我聊天。')

    @staticmethod
    def console_button(parent, label, command, primary=False):
        # The artwork follows the button state while Tk handles focus and keyboard activation.
        images = []
        for color in (('#316185', '#24506f', '#687e91') if primary else
                      ('#dce8f3', '#cbdced', '#e9eef5')):
            art = tk.PhotoImage(master=parent, width=88, height=36)
            for y in range(36):
                cut = max(0, 9 - y, y - 26)
                art.put('#749bb8', to=(cut, y, 88 - cut, y + 1))
                if 0 < y < 35:
                    art.put(color, to=(cut + 1, y, 87 - cut, y + 1))
            images.append(art)
        button = tk.Button(parent, text=label, command=command, image=images[0], compound='center',
                           fg='white' if primary else '#243e55', font=('Microsoft YaHei UI', 9),
                           relief='flat', bd=0, padx=0, pady=0, bg=parent.cget('bg'),
                           activebackground=parent.cget('bg'), activeforeground='white' if primary else '#243e55',
                           highlightthickness=1, highlightcolor='#316185',
                           highlightbackground=parent.cget('bg'), disabledforeground='#f4f7fa')
        button.images = images
        button.bind('<Enter>', lambda event: button.configure(image=images[1]) if button['state'] != 'disabled' else None)
        button.bind('<Leave>', lambda event: button.configure(image=images[0]))
        button.bind('<Return>', lambda event: button.invoke())
        return button

    def toggle_voice(self):
        if self.voice_process is not None:
            self.stop_voice()
        else:
            self.start_voice('listen')

    def start_voice(self, mode, text=''):
        if self.voice_process is not None:
            return
        try:
            process = subprocess.Popen(
                ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                 '-File', str(Path(__file__).with_name('voice.ps1')), mode],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except (OSError, AttributeError):
            self.voice_status.configure(text='无法启动 Windows 语音服务')
            return
        self.voice_process = process
        self.voice_button.configure(text='取消聆听' if mode == 'listen' else '停止朗读')
        self.voice_status.configure(text='正在聆听，请说话…' if mode == 'listen' else '正在朗读…')

        def worker():
            try:
                output, error = process.communicate(text, timeout=25 if mode == 'listen' else 120)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
                output, error = '', 'timeout'
            self.voice_results.put((process, mode, output.strip(), error.strip()))

        threading.Thread(target=worker, daemon=True).start()

    def stop_voice(self):
        process = self.voice_process
        self.voice_process = None
        if process is not None and process.poll() is None:
            process.terminate()
        self.voice_button.configure(text='语音输入')
        self.voice_status.configure(text='识别后可编辑再发送')

    def poll_voice(self):
        try:
            process, mode, output, error = self.voice_results.get_nowait()
        except queue.Empty:
            return
        if process is not self.voice_process:
            return
        self.stop_voice()
        if process.returncode:
            if 'zh-CN' in error:
                detail = '语音识别' if mode == 'listen' else '文本转语音'
                self.say(f'系统：未找到简体中文桌面{detail}组件。请在 Windows 语言设置中检查简体中文语音组件。')
            else:
                self.say('系统：语音操作失败，请检查麦克风权限或 Windows 语音设置。')
        elif mode == 'listen':
            if output:
                prefix = ' ' if self.input.get().strip() else ''
                self.input.insert('end', prefix + output)
                self.input.focus_set()
                self.voice_status.configure(text='已转写，按 Enter 发送')
            else:
                self.voice_status.configure(text='没有听清，请再试一次')

    def settings(self):
        if self.busy:
            messagebox.showinfo('请稍候', '当前请求结束后可修改配置。')
            return
        dialog = tk.Toplevel(self.root)
        dialog.title('AI 接口设置')
        dialog.transient(self.root)
        dialog.grab_set()
        fields = {}
        provider = tk.StringVar(value=self.config.get('provider', 'DeepSeek'))
        ttk.Label(dialog, text='服务商').grid(row=0, column=0, padx=10, pady=8)
        picker = ttk.Combobox(dialog, textvariable=provider, values=list(PRESETS), state='readonly')
        picker.grid(row=0, column=1, sticky='ew')
        for row, (key, label) in enumerate([('base_url', 'API 基础地址'), ('model', '模型名称'), ('api_key', 'API Key')], 1):
            ttk.Label(dialog, text=label).grid(row=row, column=0, padx=10, pady=8)
            fields[key] = tk.StringVar(value=self.api_key if key == 'api_key' else self.config.get(key, ''))
            ttk.Entry(dialog, textvariable=fields[key], width=54, show='*' if key == 'api_key' else '').grid(row=row, column=1, padx=10)

        def preset(event=None):
            url, model = PRESETS[provider.get()]
            fields['base_url'].set(url)
            fields['model'].set(model)
            fields['api_key'].set('')

        picker.bind('<<ComboboxSelected>>', preset)
        if not self.config:
            preset()
        ttk.Label(dialog, text='密钥仅用于本次运行，不写入磁盘。切换服务会清空对话上下文。\n支持 Chat Completions 兼容接口；Ollama 填已安装模型名，密钥可留空。\n发送时，对话内容将提交到填写的 API 地址。').grid(row=4, column=0, columnspan=2, padx=10, pady=10)

        def save():
            config = {key: value.get().strip() for key, value in fields.items()}
            config['provider'] = provider.get()
            try:
                validate(config)
                CONFIG.write_text(json.dumps({k: v for k, v in config.items() if k != 'api_key'}, ensure_ascii=False, indent=2), encoding='utf-8')
            except (ValueError, OSError) as exc:
                messagebox.showerror('无法保存', str(exc), parent=dialog)
                return
            self.api_key = config.pop('api_key')
            self.config = config
            self.history = []
            self.ai_status.configure(text='AI：' + provider.get() + ' / ' + config['model'])
            self.say('系统：已更新 AI 配置，开始新对话。')
            dialog.destroy()

        ttk.Button(dialog, text='保存并使用', command=save).grid(row=5, column=1, pady=12)

    def clear_chat(self):
        if not self.busy:
            self.history = []
            self.say('系统：已开始新对话。')

    def send(self):
        text = self.input.get().strip()
        if self.busy or not text:
            return
        config = dict(self.config, api_key=self.api_key)
        try:
            validate(config)
        except (KeyError, ValueError):
            messagebox.showinfo('配置 AI', '请先打开“AI 接口设置”，填写地址、模型和密钥。')
            return
        self.input.delete(0, 'end')
        self.say('你：' + text)
        self.busy = True
        self.send_button.configure(state='disabled', text='回答中…')
        self.clear_button.configure(state='disabled')
        messages = [{'role': 'system', 'content': (
            '你是自然、机灵、随和的中文聊天伙伴，也能在需要时帮忙管事。'
            '优先回应用户当下的话题和情绪，记住本轮对话的细节，按用户口吻调整语气。'
            '能陪聊、解释、出主意或讲故事；适合时轻松接话，避免模板式寒暄和每次都追问。'
            'reply 用适合直接朗读的自然中文。只返回 JSON 对象，不要输出 Markdown，格式为 '
            '{"reply":"给用户的自然语言回复","tasks":[{"title":"任务名","scheduled":"YYYY-MM-DD HH:MM"}]}。'
            '仅在用户清楚表示要你记录、安排或提醒时提取任务，包括多件事。'
            '顺口提到的计划、吐槽、头脑风暴、征求建议不视为委托。'
            '普通聊天、假设和修改或删除请求返回空 tasks。没有明确提醒时间或只有截止日期时，'
            'scheduled 填空字符串，不自行猜测；明确给出相对提醒时间时按当前时间换算。'
            '新消息补充任务信息时可参考对话上下文。程序会让用户确认草案，不要宣称已保存。'
            '当前电脑本地时间：' + dt.datetime.now().isoformat(timespec='minutes')
        )}] + self.history[-20:] + [{'role': 'user', 'content': text}]

        def worker():
            try:
                self.results.put((text, chat(config, messages), None))
            except Exception as exc:
                self.results.put((text, None, str(exc).replace(self.api_key, '[密钥]') if self.api_key else str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def poll_ai(self):
        self.poll_voice()
        try:
            text, answer, problem = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            self.send_button.configure(state='normal', text='发送')
            self.clear_button.configure(state='normal')
            if problem:
                self.say('请求失败：' + problem + '（可重新输入发送）')
            else:
                self.history.extend([{'role': 'user', 'content': text}, {'role': 'assistant', 'content': answer}])
                reply, tasks = self.parse_answer(answer)
                self.say('管家：' + reply)
                if self.auto_speak.get():
                    self.start_voice('speak', reply)
                if tasks:
                    self.confirm_tasks(tasks)
        self.root.after(100, self.poll_ai)

    @staticmethod
    def parse_answer(answer):
        cleaned = answer.strip()
        if cleaned.startswith('```') and cleaned.endswith('```'):
            cleaned = cleaned.partition('\n')[2][:-3].strip()
        try:
            data = json.loads(cleaned)
        except ValueError:
            return answer, []
        if not isinstance(data, dict):
            return answer, []
        reply = data.get('reply')
        tasks = []
        candidates = data.get('tasks')
        now = dt.datetime.now().replace(second=0, microsecond=0)
        for candidate in candidates[:20] if isinstance(candidates, list) else []:
            if not isinstance(candidate, dict):
                continue
            title = candidate.get('title')
            if not isinstance(title, str) or not title.strip():
                continue
            try:
                parsed = dt.datetime.strptime(candidate.get('scheduled'), '%Y-%m-%d %H:%M')
                scheduled = parsed.isoformat(timespec='minutes') if parsed >= now else ''
            except (TypeError, ValueError):
                scheduled = ''
            task = (title.strip()[:200], scheduled)
            if task not in tasks:
                tasks.append(task)
        return reply if isinstance(reply, str) else '请查看任务草案。', tasks

    def confirm_tasks(self, tasks):
        preview = '\n'.join(f'• {title} · {time.replace("T", " ") if time else "待安排"}'
                            for title, time in tasks)
        if messagebox.askyesno('保存任务草案', preview + '\n\n将以上任务加入清单？', parent=self.root):
            with self.db:
                self.db.executemany('INSERT INTO tasks(title, scheduled) VALUES (?, ?)', tasks)
            self.refresh()
            self.say(f'系统：已保存 {len(tasks)} 项任务。')
        else:
            self.say('系统：已取消保存任务草案。')

    def delete_task(self):
        task = self.selected()
        if task is None:
            return
        title, = self.db.execute('SELECT title FROM tasks WHERE id=?', (task,)).fetchone()
        if messagebox.askyesno('删除任务', f'删除「{title}」及其提醒？', parent=self.root):
            with self.db:
                self.db.execute('DELETE FROM tasks WHERE id=?', (task,))
            self.refresh()

    def edit_time(self):
        task = self.selected()
        if task is None:
            return
        scheduled, status = self.db.execute('SELECT scheduled,status FROM tasks WHERE id=?', (task,)).fetchone()
        if status != '待完成':
            return
        value = simpledialog.askstring('提醒时间', '输入 YYYY-MM-DD HH:MM，留空则取消提醒。',
                                      initialvalue=scheduled.replace('T', ' '), parent=self.root)
        if value is None:
            return
        try:
            scheduled = dt.datetime.strptime(value.strip(), '%Y-%m-%d %H:%M').isoformat(timespec='minutes') if value.strip() else ''
        except ValueError:
            messagebox.showerror('时间格式错误', '请使用 YYYY-MM-DD HH:MM 格式。', parent=self.root)
            return
        with self.db:
            self.db.execute('UPDATE tasks SET scheduled=?, reminded=0 WHERE id=?', (scheduled, task))
        self.refresh()

    def say(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', text + '\n', 'user' if text.startswith('你：') else 'system' if text.startswith('系统：') else ())
        self.log.see('end')
        self.log.configure(state='disabled')

    def refresh(self):
        for item in self.table.get_children():
            self.table.delete(item)
        for row in self.db.execute('SELECT id,title,scheduled,status FROM tasks ORDER BY scheduled'):
            self.table.insert('', 'end', iid=str(row[0]), values=(row[1], row[2].replace('T', ' ') or '待安排', row[3]))

    def add(self):
        title = simpledialog.askstring('新增任务', '要做什么？', parent=self.root)
        if not title or not title.strip():
            return
        time = simpledialog.askstring('计划时间', '输入时间，格式：2026-12-01 20:00', initialvalue=(dt.datetime.now() + dt.timedelta(hours=1)).strftime('%Y-%m-%d %H:%M'), parent=self.root)
        if time is None:
            return
        try:
            parsed = dt.datetime.strptime(time.strip(), '%Y-%m-%d %H:%M')
        except ValueError:
            messagebox.showerror('时间格式错误', '请使用 YYYY-MM-DD HH:MM 格式。')
            return
        if parsed < dt.datetime.now() and not messagebox.askyesno('时间已过去', '该时间已经过去，保存后将立即提醒。继续吗？'):
            return
        self.db.execute('INSERT INTO tasks(title,scheduled) VALUES (?,?)', (title.strip(), parsed.isoformat(timespec='minutes')))
        self.db.commit()
        self.say('已保存：' + title.strip())
        self.refresh()

    def selected(self):
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo('选择任务', '请先选择一项任务。')
            return None
        return int(selection[0])

    def complete(self):
        task = self.selected()
        if task is not None:
            self.db.execute('UPDATE tasks SET status="已完成" WHERE id=?', (task,))
            self.db.commit()
            self.refresh()

    def snooze(self):
        task = self.selected()
        if task is not None:
            time = (dt.datetime.now() + dt.timedelta(minutes=10)).isoformat(timespec='minutes')
            self.db.execute('UPDATE tasks SET scheduled=?, reminded=0 WHERE id=? AND status="待完成"', (time, task))
            self.db.commit()
            self.refresh()

    def check(self):
        now = dt.datetime.now().isoformat(timespec='minutes')
        rows = self.db.execute('SELECT id,title FROM tasks WHERE status="待完成" AND reminded=0 AND scheduled<>"" AND scheduled<=?', (now,)).fetchall()
        if rows:
            self.db.executemany('UPDATE tasks SET reminded=1 WHERE id=?', [(row[0],) for row in rows])
            self.db.commit()
            self.root.bell()
            messagebox.showinfo('管家提醒', '\n'.join(title for _, title in rows), parent=self.root)
        self.root.after(1000, self.check)

    def close(self):
        self.stop_voice()
        self.db.close()
        self.root.destroy()


if __name__ == '__main__':
    window = tk.Tk()
    Butler(window)
    window.mainloop()
