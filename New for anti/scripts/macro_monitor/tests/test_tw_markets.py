import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macro_monitor import card_news as cn  # noqa: E402
from macro_monitor import tw_market_flow as tf  # noqa: E402
from macro_monitor import tw_pmi  # noqa: E402

DAY = {"stat": "OK", "data": [
    ["自營商(自行買賣)", "1", "2", "-3,213,262,887"], ["自營商(避險)", "1", "2", "-2,481,298,050"],
    ["投信", "1", "2", "4,914,085,686"], ["外資及陸資(不含外資自營商)", "1", "2", "-267,118,057"],
    ["外資自營商", "0", "0", "0"], ["合計", "1", "2", "-1,047,593,308"]]}


def test_parse_flows_groups_rows():
    f = tf.parse_flows(DAY)
    assert f == {"foreign": -267118057.0, "trust": 4914085686.0, "dealer": -5694560937.0}
    assert tf.parse_flows({"stat": "很抱歉，沒有符合條件的資料!"}) is None


def test_roc_date_and_closes():
    doc = {"stat": "OK", "fields": ["日期", "成交股數", "成交金額", "成交筆數", "發行量加權股價指數", "漲跌點數"],
           "data": [["115/11/02", "1", "2", "3", "44,920.14", "-291.69"]]}
    assert tf.parse_closes(doc) == {"2026-11-02": 44920.14}


def test_update_reads_only_missing_days():
    calls = []

    def fetch(url):
        calls.append(url)
        if "FMTQIK" in url:
            return {"stat": "OK", "fields": ["日期", "發行量加權股價指數"], "data": [["115/12/01", "41,000"], ["115/12/02", "41,250"]]}
        return DAY
    store = {"months": {}, "days": {"2026-12-01": {"foreign": 1.0, "trust": 0.0, "dealer": 0.0, "close": 41000.0}}}
    tf.update(store, date(2026, 12, 2), months_from="2026-12", days_from="2026-12-01", fetch=fetch)
    assert [u for u in calls if "type=day" in u] == [tf.DAY.format(d="20261202")]
    assert store["days"]["2026-12-02"]["close"] == 41250.0 and store["days"]["2026-12-01"]["foreign"] == 1.0


def test_level_panel_bands_by_close():
    days = {f"2026-01-{i + 1:02d}": {"foreign": 10.0, "trust": -1.0, "dealer": 0.0, "close": 40100.0 + (i % 3) * 1000}
            for i in range(24)}
    p = tf.level_panel({"months": {}, "days": days})
    assert p["dates"] == ["40k", "41k", "42k"]
    assert p["series"][0]["values"] == [80.0, 80.0, 80.0]


def test_pmi_headline_and_cross_check():
    text = "2026年11月經季節調整後之台灣製造業PMI已連續14個月擴張，惟指數回跌3.9個百分點至58.6%，為2026年4月以來最慢擴張速度。"
    assert tw_pmi.headline_from_text(text) == (-3.9, 58.6)
    book = {"total": {"PMI": {"2026-10": 62.5}}}
    book, note = tw_pmi.with_release(book, {"month": "2026-11", "text": text})
    assert note is None and book["total"]["PMI"]["2026-11"] == 58.6
    bad = {"total": {"PMI": {"2026-10": 60.0}}}
    bad, note = tw_pmi.with_release(bad, {"month": "2026-11", "text": text})
    assert note and "2026-11" not in bad["total"]["PMI"]


def test_taiwan_news_filters():
    feeds = {"cbc": [{"title": "新台幣匯率由市場供需決定", "url": "u1", "published_at": "2026-11-30"},
                     {"title": "券幣數位博物館特展", "url": "u2", "published_at": "2026-12-01"}]}
    off = cn.official_for("usdtwd", feeds, [], cn.TW_CARDS)
    assert [x["url"] for x in off] == ["u1"] and off[0]["source"] == "대만 중앙은행"

    def google(lang, q):
        return [{"title": "Taiwan dollar slides on outflows", "url": "a", "source": "x", "published_at": "2026-12-01"},
                {"title": "Dollar slides on outflows", "url": "b", "source": "x", "published_at": "2026-12-01"}]
    press = cn.press_for("usdtwd", google, date(2026, 12, 3), cn.TW_CARDS, cn.TW_MARK)
    assert [x["url"] for x in press] == ["a"]


def test_margin_and_foreign_hold():
    m = tf.parse_margin({"stat": "OK", "tables": [{"data": [
        ["融資(交易單位)", "1", "2", "3", "4", "8,626,386"], ["融券(交易單位)", "1", "2", "3", "4", "202,320"],
        ["融資金額(仟元)", "1", "2", "3", "4", "434,179,602"]]}]})
    assert m == {"margin_loan_eok": 4341.8, "short_lots": 202320.0}
    q = {"stat": "OK", "tables": [{"fields": ["證券代號", "證券名稱", "國際證券編碼", "發行股數", "x", "全體外資及陸資持有股數"],
                                   "data": [["2330", "TSMC", "", "100", "", "70"], ["1101", "A", "", "1,000", "", "100"],
                                            ["0050", "ETF", "", "1,000", "", "0"]]}]}
    px = {"stat": "OK", "tables": [{"fields": ["證券代號", "收盤價"], "data": [["2330", "1,000"], ["1101", "10"], ["0050", "100"]]}]}
    # value weighted: (70*1000 + 100*10) / (100*1000 + 1000*10) = 71000 / 110000; the ETF is left out
    assert tf.foreign_hold_pct(q, px) == round(71000 / 110000 * 100, 3)


def test_quarterly_expiry_third_wednesday_and_publish():
    assert tf.quarterly_expiries(["2026-03-17", "2026-03-18", "2026-03-19", "2026-04-01"]) == ["2026-03-18"]
    days = {f"2026-03-{i:02d}": {"foreign": 1.0, "trust": 2.0, "dealer": 3.0, "close": 30000.0 + i,
                                 "margin_loan_eok": 4000.0, "short_lots": 10.0, "foreign_hold_pct": 47.0} for i in range(1, 26)}
    doc = tf.publish({"months": {}, "days": days})
    assert doc["n_days"] == 25 and doc["quarterly_expiries"] == ["2026-03-18"]
    assert doc["days"][0] == {"date": "2026-03-01", "close": 30001.0, "foreign": 1.0, "trust": 2.0, "dealer": 3.0, "foreign_hold_pct": 47.0}
    assert doc["credit"][0]["margin_loan_eok"] == 4000.0
