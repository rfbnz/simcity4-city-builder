"""python money.py save.sc4 [amount output.sc4]

Reads the treasury of a city, or writes a copy with a new amount (1 to 1,000,000,000).
Only for a city that was already founded and saved: on founding, the game replaces the amount with the one for the chosen difficulty.
money.html does the same in a browser, without Python."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *

T_MONEY = 0xE990BE01
LIMIT = 1_000_000_000


def record(S):
    d = S[T_MONEY]
    if len(d) < 30 or u('<II', d) != (len(d), crc(d[8:])):
        raise ValueError('treasury record not found or not in the expected form; nothing was written')
    return d


def money(S):
    return u('<q', record(S), 14)[0]


def set_money(S, amount):
    if not 1 <= amount <= LIMIT:
        raise ValueError('use an amount from 1 to 1,000,000,000')
    d = bytearray(record(S))
    struct.pack_into('<qq', d, 14, amount, amount)
    S[T_MONEY] = seal(d)


if __name__ == '__main__':
    if len(sys.argv) not in (2, 4):
        sys.exit(__doc__)
    S = Save(sys.argv[1])
    print('money: {:,}'.format(money(S)))
    if len(sys.argv) == 4:
        if os.path.exists(sys.argv[3]):
            sys.exit('the output file already exists; choose a new path')
        set_money(S, int(sys.argv[2].replace(',', '').replace('.', '').replace('_', '')))
        S.write(sys.argv[3])
        print('after: {:,}'.format(money(Save(sys.argv[3]))))
