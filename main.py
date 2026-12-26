import csv
import os
import sqlite3
from datetime import datetime
from kivy.app import App
from kivy.metrics import dp
from kivy.utils import get_color_from_hex
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from roulette_engine import analyze, validate_number, color, bankroll_summary, backtest_strategies

BG = "#101114"
PANEL = "#1B1D22"
GOLD = "#D6AD55"
WHITE = "#F3F0E8"
MUTED = "#A7A29A"
RED = "#B84040"
BLACK = "#292B30"
GREEN = "#247B54"

def make_label(text="", size=13, color=WHITE, markup=False, height=None):
    return Label(text=text, markup=markup, color=get_color_from_hex(color),
                 font_size=f"{size}sp", size_hint_y=None if height else 1,
                 height=dp(height) if height else 0, halign="left", valign="middle")

class LuckyBearApp(App):
    def build(self):
        self.title = "LuckyBear Analyzer ULTRA"
        self.db_path = os.path.join(self.user_data_dir, "luckybear_ultra.db")
        self.init_db()
        root = BoxLayout(orientation="vertical", padding=dp(9), spacing=dp(7))
        with root.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*get_color_from_hex(BG))
            self.bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: setattr(self.bg, "pos", root.pos),
                  size=lambda *_: setattr(self.bg, "size", root.size))

        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(61), spacing=dp(0))
        header.add_widget(Label(text="[b]LUCKYBEAR[/b]  [color=#D6AD55]ULTRA[/color]",
                                markup=True, color=get_color_from_hex(WHITE), font_size="23sp"))
        header.add_widget(Label(text="EUROPEAN ROULETTE  •  SINGLE ZERO  •  0–36",
                                color=get_color_from_hex(MUTED), font_size="10sp"))
        root.add_widget(header)

        self.status = Label(text="Готов к работе · история сохраняется автоматически",
                            size_hint_y=None, height=dp(23), color=get_color_from_hex(MUTED),
                            font_size="11sp")
        root.add_widget(self.status)

        tabs = TabbedPanel(do_default_tab=False, tab_width=dp(105), background_color=get_color_from_hex(PANEL),
                           strip_image="", tab_height=dp(42))
        self.tabs = tabs
        for name, builder in [
            ("КОЛЕСО", self.build_wheel_tab),
            ("СТАТИСТИКА", self.build_stats_tab),
            ("АНАЛИЗ", self.build_analysis_tab),
            ("ИСТОРИЯ", self.build_history_tab),
            ("БАНКРОЛЛ", self.build_bankroll_tab),
        ]:
            item = TabbedPanelItem(text=name)
            item.add_widget(builder())
            tabs.add_widget(item)
        root.add_widget(tabs)
        self.tabs.default_tab = tabs.tab_list[-1]
        self.tabs.default_tab = tabs.tab_list[-1]
        self.refresh_all()
        return root

    def init_db(self):
        with sqlite3.connect(self.db_path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS spins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                number INTEGER NOT NULL CHECK(number BETWEEN 0 AND 36),
                created_at TEXT NOT NULL,
                stake REAL NOT NULL DEFAULT 0,
                payout REAL NOT NULL DEFAULT 0
            )""")

    def rows(self):
        with sqlite3.connect(self.db_path) as db:
            return db.execute("SELECT id, number, created_at, stake, payout FROM spins ORDER BY id").fetchall()

    def section(self, text):
        return Label(text=f"[b]{text}[/b]", markup=True, color=get_color_from_hex(GOLD),
                     size_hint_y=None, height=dp(29), halign="left")

    def styled_button(self, text, callback=None, bg=PANEL, fg=GOLD, height=42):
        b = Button(text=text, size_hint_y=None, height=dp(height), background_normal="",
                   background_color=get_color_from_hex(bg), color=get_color_from_hex(fg),
                   font_size="13sp")
        if callback: b.bind(on_release=callback)
        return b

    def make_scroll(self):
        scroll = ScrollView()
        body = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8),
                         size_hint_y=None)
        body.bind(minimum_height=body.setter("height"))
        scroll.add_widget(body)
        return scroll, body

    def build_wheel_tab(self):
        scroll, body = self.make_scroll()
        body.add_widget(self.section("ВВОД РЕЗУЛЬТАТА"))
        body.add_widget(Label(text="Нажмите на число, выпавшее на европейском колесе.",
                              color=get_color_from_hex(MUTED), size_hint_y=None, height=dp(24),
                              font_size="12sp"))
        pad = GridLayout(cols=3, spacing=dp(5), size_hint_y=None, height=dp(445))
        # European table-like entry pad. Each number is selectable with one tap.
        for n in range(37):
            bg = GREEN if n == 0 else (RED if color(n) == "red" else BLACK)
            b = Button(text=str(n), background_normal="", background_color=get_color_from_hex(bg),
                       color=get_color_from_hex(WHITE), font_size="18sp")
            b.bind(on_release=lambda btn, value=n: self.add_number(value))
            pad.add_widget(b)
        body.add_widget(pad)
        body.add_widget(self.section("ПОСЛЕДНИЕ ВЫПАДЕНИЯ"))
        self.latest_label = Label(text="Пока нет данных", color=get_color_from_hex(WHITE),
                                  size_hint_y=None, height=dp(50), halign="left",
                                  valign="middle", font_size="14sp")
        body.add_widget(self.latest_label)
        body.add_widget(self.styled_button("ОТМЕНИТЬ ПОСЛЕДНИЙ РЕЗУЛЬТАТ", self.undo_last))
        body.add_widget(self.styled_button("ИМПОРТ CSV", self.import_csv))
        return scroll

    def build_stats_tab(self):
        scroll, body = self.make_scroll()
        body.add_widget(self.section("ОБЩАЯ СТАТИСТИКА"))
        self.stats_summary = self.report_label()
        body.add_widget(self.stats_summary)
        body.add_widget(self.section("ЧАСТОТА ВСЕХ 37 ЧИСЕЛ"))
        self.stats_numbers = self.report_label()
        body.add_widget(self.stats_numbers)
        body.add_widget(self.section("ЦВЕТ / ДЮЖИНЫ / КОЛОНКИ"))
        self.stats_groups = self.report_label()
        body.add_widget(self.stats_groups)
        return scroll

    def build_analysis_tab(self):
        scroll, body = self.make_scroll()
        body.add_widget(self.section("ИСТОРИЧЕСКИЕ ЛИДЕРЫ"))
        self.analysis_hot = self.report_label()
        body.add_widget(self.analysis_hot)
        body.add_widget(self.section("СЕКТОРЫ ЕВРОПЕЙСКОГО КОЛЕСА"))
        self.analysis_sectors = self.report_label()
        body.add_widget(self.analysis_sectors)
        body.add_widget(self.section("РЕТРОСПЕКТИВНЫЙ ТЕСТ СТАВОК"))
        self.analysis_backtest = self.report_label()
        body.add_widget(self.analysis_backtest)
        body.add_widget(Label(text="Это анализ прошлой выборки, а не прогноз следующего вращения. "
                                   "На честном колесе каждый спин независим.",
                              color=get_color_from_hex(MUTED), size_hint_y=None,
                              height=dp(52), font_size="11sp"))
        return scroll

    def build_history_tab(self):
        scroll, body = self.make_scroll()
        body.add_widget(self.section("ЖУРНАЛ ВРАЩЕНИЙ"))
        self.history_text = self.report_label()
        body.add_widget(self.history_text)
        body.add_widget(self.styled_button("ЭКСПОРТ CSV", self.export_csv))
        body.add_widget(self.styled_button("ОЧИСТИТЬ ИСТОРИЮ", self.clear_history, bg="#482727"))
        return scroll

    def build_bankroll_tab(self):
        scroll, body = self.make_scroll()
        body.add_widget(self.section("УЧЁТ СТАВОК"))
        body.add_widget(Label(text="Укажите сумму ставки и общую выплату (включая возвращённую ставку) "
                                   "перед нажатием на выпавшее число.",
                              color=get_color_from_hex(MUTED), size_hint_y=None,
                              height=dp(48), font_size="12sp"))
        self.stake = TextInput(hint_text="Ставка", multiline=False, input_filter="float",
                               size_hint_y=None, height=dp(44))
        self.payout = TextInput(hint_text="Выплата всего", multiline=False, input_filter="float",
                                size_hint_y=None, height=dp(44))
        body.add_widget(self.stake); body.add_widget(self.payout)
        body.add_widget(self.section("СВОДКА"))
        self.bankroll_text = self.report_label()
        body.add_widget(self.bankroll_text)
        body.add_widget(Label(text="Для вращений без ставки оставьте оба поля пустыми. "
                                   "Приложение ведёт только учёт; оно не управляет ставками.",
                              color=get_color_from_hex(MUTED), size_hint_y=None,
                              height=dp(45), font_size="11sp"))
        return scroll

    def report_label(self):
        lbl = Label(text="", markup=True, color=get_color_from_hex(WHITE),
                    size_hint_y=None, halign="left", valign="top", font_size="13sp",
                    padding=(dp(6), dp(7)))
        lbl.bind(width=lambda obj, width: setattr(obj, "text_size", (width, None)),
                 texture_size=lambda obj, size: setattr(obj, "height", size[1] + dp(18)))
        return lbl

    def add_number(self, number):
        try:
            stake = float(self.stake.text.replace(",", ".")) if getattr(self, "stake", None) and self.stake.text.strip() else 0
            payout = float(self.payout.text.replace(",", ".")) if getattr(self, "payout", None) and self.payout.text.strip() else 0
            if stake < 0 or payout < 0: raise ValueError
        except ValueError:
            self.message("Проверьте значения", "Ставка и выплата должны быть неотрицательными числами.")
            return
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT INTO spins(number,created_at,stake,payout) VALUES(?,?,?,?)",
                       (number, datetime.now().isoformat(timespec="seconds"), stake, payout))
        if getattr(self, "stake", None): self.stake.text = ""
        if getattr(self, "payout", None): self.payout.text = ""
        self.status.text = f"Добавлено число {number} · запись сохранена"
        self.refresh_all()

    def refresh_all(self):
        records = self.rows()
        nums = [r[1] for r in records]
        a = analyze(nums)
        bank = bankroll_summary([{"stake":r[3], "payout":r[4]} for r in records])
        if not nums:
            empty = "Пока нет результатов. Добавьте числа на вкладке «Колесо»."
            for attr in ["stats_summary","stats_numbers","stats_groups","analysis_hot",
                         "analysis_sectors","analysis_backtest","history_text","bankroll_text"]:
                if hasattr(self, attr): getattr(self, attr).text = empty
            if hasattr(self, "latest_label"): self.latest_label.text = "Пока нет данных"
            return
        self.latest_label.text = "   ·   ".join(str(n) for n in nums[-12:][::-1])
        self.stats_summary.text = (
            f"[b]Всего вращений:[/b] {a['total']}\n"
            f"[b]Ожидаемая частота на число:[/b] {a['expected_per_number']:.2f}\n"
            f"[b]Теоретический шанс числа:[/b] 2.703%\n"
            f"[b]Теоретический шанс красного/чёрного:[/b] 48.649%\n"
            f"[b]Преимущество казино:[/b] 2.70%")
        by_num = sorted(a["rows"], key=lambda x:x["number"])
        self.stats_numbers.text = "\n".join(
            f"{r['number']:>2}  ·  {r['count']:>4} раз  ·  {r['frequency_pct']:>6.2f}%"
            for r in by_num)
        self.stats_groups.text = (
            f"[b]Цвет:[/b] красное {a['red']}  |  чёрное {a['black']}  |  зеро {a['green']}\n"
            f"[b]Дюжины:[/b] {a['dozens'][0]}  |  {a['dozens'][1]}  |  {a['dozens'][2]}\n"
            f"[b]Колонки:[/b] {a['columns'][0]}  |  {a['columns'][1]}  |  {a['columns'][2]}\n"
            f"[b]Чёт / нечёт:[/b] {a['parity']['even']}  |  {a['parity']['odd']}")
        self.analysis_hot.text = (
            "[b]Чаще всего в этой истории:[/b]\n" +
            "\n".join(f"№ {x['number']} — {x['count']} ({x['frequency_pct']:.1f}%)" for x in a["hot"]) +
            "\n\n[b]Реже всего в этой истории:[/b]\n" +
            "\n".join(f"№ {x['number']} — {x['count']}" for x in a["cold"]))
        self.analysis_sectors.text = "\n".join(
            f"Число {n}: попадало в окрестность ±2 позиций {c} раз"
            for n,c in a["wheel_neighborhood_rank"])
        bt = backtest_strategies(nums)
        self.analysis_backtest.text = "\n".join(
            f"{x['strategy']}: {x['net']:+.2f} ед. ({x['roi_pct']:+.1f}%) · попаданий {x['hits']}/{x['spins']}"
            for x in bt)
        self.history_text.text = "\n".join(
            f"#{r[0]}  {r[1]:>2}  ·  {r[2].replace('T',' ')}  ·  ставка {r[3]:.2f}  ·  выплата {r[4]:.2f}"
            for r in records[::-1][:250])
        self.bankroll_text.text = (
            f"[b]Всего ставок:[/b] {bank['records']}\n"
            f"[b]Поставлено:[/b] {bank['stake']:.2f}\n"
            f"[b]Выплачено:[/b] {bank['payout']:.2f}\n"
            f"[b]Чистый результат:[/b] {bank['net']:+.2f}\n"
            f"[b]ROI:[/b] {bank['roi_pct']:+.2f}%\n"
            f"[b]Результатов без ставки:[/b] {sum(1 for r in records if not r[3] and not r[4])}")

    def undo_last(self, *_):
        with sqlite3.connect(self.db_path) as db:
            db.execute("DELETE FROM spins WHERE id=(SELECT MAX(id) FROM spins)")
        self.refresh_all()
        self.status.text = "Последняя запись удалена"

    def import_csv(self, *_):
        chooser = FileChooserListView(filters=["*.csv"], path=os.path.expanduser("~"))
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        box.add_widget(chooser)
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        pop = Popup(title="Импорт CSV", content=box, size_hint=(.94,.88))
        ok = Button(text="Импортировать"); cancel = Button(text="Отмена")
        row.add_widget(ok); row.add_widget(cancel); box.add_widget(row)
        cancel.bind(on_release=pop.dismiss)
        ok.bind(on_release=lambda *_: self._do_import(chooser.selection, pop))
        pop.open()

    def _do_import(self, selection, pop):
        if not selection: return
        try:
            with open(selection[0], newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames or "number" not in [x.strip().lower() for x in reader.fieldnames]:
                    raise ValueError("CSV должен содержать столбец number.")
                key = next(k for k in reader.fieldnames if k.strip().lower() == "number")
                batch = []
                for row in reader:
                    n = validate_number(row[key])
                    stake = float(row.get("stake") or 0)
                    payout = float(row.get("payout") or 0)
                    if stake < 0 or payout < 0: raise ValueError("Отрицательные суммы недопустимы.")
                    ts = row.get("timestamp") or datetime.now().isoformat(timespec="seconds")
                    batch.append((n, ts, stake, payout))
            with sqlite3.connect(self.db_path) as db:
                db.executemany("INSERT INTO spins(number,created_at,stake,payout) VALUES(?,?,?,?)", batch)
            pop.dismiss(); self.status.text = f"Импортировано записей: {len(batch)}"; self.refresh_all()
        except Exception as e:
            self.message("Ошибка импорта", str(e))

    def export_csv(self, *_):
        path = os.path.join(self.user_data_dir, "luckybear_export.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["number","timestamp","stake","payout"])
            for _,n,ts,stake,payout in self.rows(): w.writerow([n,ts,stake,payout])
        self.message("Экспорт завершён", f"Файл сохранён:\n{path}")

    def clear_history(self, *_):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        box.add_widget(Label(text="Удалить всю историю вращений?"))
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        pop = Popup(title="Подтверждение", content=box, size_hint=(.85,.35))
        yes = Button(text="Удалить"); no = Button(text="Отмена")
        row.add_widget(yes); row.add_widget(no); box.add_widget(row)
        no.bind(on_release=pop.dismiss)
        def clear(*_):
            with sqlite3.connect(self.db_path) as db: db.execute("DELETE FROM spins")
            pop.dismiss(); self.refresh_all(); self.status.text = "История очищена"
        yes.bind(on_release=clear); pop.open()

    def message(self, title, msg):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        box.add_widget(Label(text=msg))
        b = Button(text="OK", size_hint_y=None, height=dp(42)); box.add_widget(b)
        p = Popup(title=title, content=box, size_hint=(.88,.42))
        b.bind(on_release=p.dismiss); p.open()

if __name__ == "__main__":
    LuckyBearApp().run()
