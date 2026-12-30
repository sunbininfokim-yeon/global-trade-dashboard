"""EEX primary EUA auction prices and manually recorded historical KRX KAU26 closes."""
import csv
import datetime as dt
import math
from pathlib import Path

import openpyxl


EEX = ('https://public.eex-group.com/eex/eua-auction-report/'
       'emission-spot-primary-market-auction-report-2026-data.xlsx')
KRX = 'https://ets.krx.co.kr/'
KAU_FILE = Path(__file__).with_name('kau26.csv')
EEX_COLUMNS = {
    0: 'Date', 2: 'Auction Name', 3: 'Contract', 4: 'Status',
    5: 'Auction Price €/tCO2', 10: 'Auction Volume tCO2',
}


def observation(date, price, volume, auction):
    if not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 0:
        raise ValueError(('invalid carbon price', date, auction))
    if not isinstance(volume, (int, float)) or not float(volume).is_integer() or volume <= 0:
        raise ValueError(('invalid carbon volume', date, auction))
    if date.year != 2026 or not auction:
        raise ValueError(('unexpected date or auction', date, auction))
    return {'date': date.isoformat(), 'price': price, 'volume': int(volume), 'auction': auction}


def auctions(path):
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook['EU ETS1']
        records = sheet.iter_rows(min_row=6, min_col=2, max_col=12, values_only=True)
        header = next(records, ())
        if not header or any(header[i] != name for i, name in EEX_COLUMNS.items()):
            raise ValueError('unexpected EEX auction columns')
        rows = []
        for date, _time, name, contract, status, price, *_bids, volume in records:
            if contract == 'T3PA' and status == 'successful':
                rows.append(observation(date.date(), price, volume, name))
        if not rows:
            raise ValueError('no successful EUA auctions')
        return sorted(rows, key=lambda row: row['date'])
    finally:
        workbook.close()


def closes(path):
    with path.open(encoding='utf-8', newline='') as source:
        rows = [observation(dt.date.fromisoformat(row['date']), int(row['close_krw']),
                            int(row['volume_t']), 'KAU26') for row in csv.DictReader(source)]
    if not rows or len({row['date'] for row in rows}) != len(rows):
        raise ValueError('empty or duplicate KAU26 observations')
    return sorted(rows, key=lambda row: row['date'])


def build(get):
    return {
        'eua': {'url': EEX, 'rows': auctions(get(EEX, 'eua.xlsx')), 'currency': 'EUR',
                'method': 'auction', 'sheet': 'EU ETS1', 'contract': 'T3PA'},
        'kau': {'url': KRX, 'rows': closes(KAU_FILE), 'currency': 'KRW',
                'method': 'close', 'manual': True, 'historical': True,
                'note_ko': 'KRX 배출권 시세조회에서 수기로 기록한 KAU26 과거 종가와 거래량입니다.'},
    }
