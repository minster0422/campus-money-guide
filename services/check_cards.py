"""Check-card search and single-benefit scenario calculation (not an issuance decision)."""
from __future__ import annotations
import json
from pathlib import Path
from decimal import Decimal, ROUND_DOWN


def load_check_cards(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding='utf-8'))


def search_cards(cards, *, query='', sectors=(), issuers=(), categories=(), kinds=(), min_rate=0, max_prev=None):
    tokens = query.casefold().split()
    result = []
    for c in cards:
        if sectors and c['sector'] not in sectors or issuers and c['issuer'] not in issuers:
            continue
        matches=[]
        for b in c['rules']:
            hay=' '.join([c['name'], c['issuer'], b['category'], b['merchants'], b['kind']]).casefold()
            if not all(t in hay for t in tokens): continue
            if categories and b['category'] not in categories: continue
            if kinds and b['kind'] not in kinds: continue
            if min_rate and (b['rate'] is None or b['rate'] < min_rate): continue
            if max_prev is not None and (b['prev'] is None or b['prev'] > max_prev): continue
            matches.append(b)
        if matches: result.append((c,matches))
    return result


def estimate(b, prev: int, amount: int, times: int, *, conditions_met: bool=True):
    """Identical eligible transactions; one benefit at a time. None means unavailable."""
    if not b['calc'] or b['prev'] is None or b['minimum'] is None: return None
    if min(prev,amount,times)<0: raise ValueError('negative inputs')
    if not conditions_met or prev < b['prev'] or amount < b['minimum']: return 0
    n=min(times,b['count']) if b['count'] is not None else times
    per=Decimal(b['fixed']) if b['fixed'] is not None else Decimal(amount)*Decimal(str(b['rate']))/100
    value=int(per.quantize(Decimal('1'),rounding=ROUND_DOWN))*n
    return min(value,b['cap']) if b['cap'] is not None else value
