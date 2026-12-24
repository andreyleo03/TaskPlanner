import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from pathlib import Path


def priority(deadline, done=False, today=None):
    """Определяет срочность по календарным дням."""
    if done:
        return 'Завершено'
    days = (date.fromisoformat(deadline) - (today or date.today())).days
    return next(label for limit, label in [(-1,'Просрочено'),(1,'Критический'),(3,'Высокий'),(7,'Средний'),(float('inf'),'Низкий')] if days <= limit)


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, deadline TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0)')
        self.db.commit()

    def save(self, title, deadline, task_id=None):
        title = title.strip()
        if not title:
            raise ValueError('Введите название задачи')
        deadline = date.fromisoformat(deadline.strip()).isoformat()
        with self.db:
            if task_id is None:
                self.db.execute('INSERT INTO tasks(title,deadline) VALUES (?,?)', (title,deadline))
            else:
                self.db.execute('UPDATE tasks SET title=?, deadline=? WHERE id=?', (title,deadline,task_id))

    def close(self):
        self.db.close()

    def rows(self):
        return self.db.execute('SELECT id,title,deadline,done FROM tasks ORDER BY done,deadline,id').fetchall()

    def toggle(self, task_id):
        with self.db:
            self.db.execute('UPDATE tasks SET done=1-done WHERE id=?',(task_id,))

    def delete(self, task_id):
        with self.db:
            self.db.execute('DELETE FROM tasks WHERE id=?',(task_id,))


class App:
    def __init__(self, root):
        self.root = root
        self.store = Store(Path(__file__).with_name('tasks.db'))
        root.title('TaskPlanner — планировщик задач')
        root.geometry('950x540')
        panel = ttk.Frame(root, padding=12)
        panel.pack(fill='both', expand=True)
        self.title = tk.StringVar()
        self.deadline = tk.StringVar(value=date.today().isoformat())
        self.filter = tk.StringVar(value='Все')
        self.stats = tk.StringVar()
        form = ttk.Frame(panel)
        form.pack(fill='x', pady=8)
        ttk.Label(form,text='Задача').pack(side='left')
        ttk.Entry(form,textvariable=self.title,width=35).pack(side='left',padx=6)
        ttk.Label(form,text='Срок (ГГГГ-ММ-ДД)').pack(side='left')
        ttk.Entry(form,textvariable=self.deadline,width=13).pack(side='left',padx=6)
        ttk.Button(form,text='Добавить',command=lambda:self.save(False)).pack(side='left')
        controls=ttk.Frame(panel); controls.pack(fill='x',pady=8)
        for label, fn in [('Сохранить изменения',lambda:self.save(True)),('Выполнить / вернуть',self.toggle),('Удалить',self.delete)]:
            ttk.Button(controls,text=label,command=fn).pack(side='left',padx=3)
        combo=ttk.Combobox(controls,textvariable=self.filter,values=['Все','Активные','Просроченные','Завершенные'],state='readonly',width=18)
        combo.pack(side='right'); combo.bind('<<ComboboxSelected>>',lambda e:self.refresh())
        self.tree=ttk.Treeview(panel,columns=('title','deadline','priority'),show='headings',selectmode='browse')
        for col,label,width in [('title','Название',450),('deadline','Срок',130),('priority','Приоритет',180)]:
            self.tree.heading(col,text=label); self.tree.column(col,width=width)
        for label,color in [('Просрочено','#ffd0d0'),('Критический','#ffdfb0'),('Высокий','#fff4b0'),('Средний','#d8eaff'),('Низкий','#d7f0d7'),('Завершено','#e4e4e4')]:
            self.tree.tag_configure(label,background=color)
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        ttk.Label(panel,textvariable=self.stats).pack(anchor='w',pady=8)
        self.refresh()
        self.last_day = date.today()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(60000,self.tick)

    def tick(self):
        if date.today() != self.last_day:
            self.last_day = date.today()
            self.refresh() if not self.tree.selection() else self.update_priorities()
        self.root.after(60000,self.tick)

    def update_priorities(self):
        # Refresh the list while retaining an unfinished edit.
        title, deadline = self.title.get(), self.deadline.get()
        self.refresh(preserve=True)
        self.root.after_idle(lambda: (self.title.set(title), self.deadline.set(deadline)))

    def close(self):
        self.store.close()
        self.root.destroy()

    def selected(self):
        ids=self.tree.selection()
        if not ids:
            messagebox.showwarning('Выбор','Выберите задачу'); return None
        return int(ids[0])

    def select(self,event=None):
        ids=self.tree.selection()
        if ids:
            title,deadline,_=self.tree.item(ids[0],'values')
            self.title.set(title); self.deadline.set(deadline)

    def save(self,edit):
        task_id=self.selected() if edit else None
        if edit and task_id is None: return
        try:
            self.store.save(self.title.get(),self.deadline.get(),task_id)
        except ValueError as exc:
            messagebox.showerror('Ошибка',str(exc)); return
        self.title.set(''); self.refresh()

    def toggle(self):
        task_id=self.selected()
        if task_id is not None: self.store.toggle(task_id); self.refresh()

    def delete(self):
        task_id=self.selected()
        if task_id is not None and messagebox.askyesno('Удаление','Удалить задачу?'):
            self.store.delete(task_id); self.refresh()

    def refresh(self, preserve=False):
        selected = self.tree.selection() if preserve else ()
        self.tree.delete(*self.tree.get_children())
        rows=self.store.rows(); completed=sum(r[3] for r in rows)
        overdue=sum(priority(r[2],r[3])=='Просрочено' for r in rows)
        for task_id,title,deadline,done in rows:
            p=priority(deadline,done); f=self.filter.get()
            if (f=='Активные' and done) or (f=='Завершенные' and not done) or (f=='Просроченные' and p!='Просрочено'): continue
            self.tree.insert('', 'end', iid=str(task_id),values=(title,deadline,p),tags=(p,))
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])
        self.stats.set(f'Всего: {len(rows)} | Активные: {len(rows)-completed} | Выполнено: {completed} | Просрочено: {overdue}')


if __name__ == '__main__':
    root=tk.Tk(); App(root); root.mainloop()
