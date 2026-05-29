#
# Copyright (c), 2026, Davide Brunato.
# All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the present
# distribution, or http://opensource.org/licenses/MIT.
#
# @author Davide Brunato <davide.brunato@gmail.com>
#
"""
Timing benchmarks for various kind of parsers, based on implementations of arithmetic calculator.
"""
import io
import pathlib
import timeit
import tokenize

from lex_yacc_calc import SlyCalcLexer, SlyCalcParser
from tdop_calc import PrattCalcParser
from tdopy_calc import TdopyCalcParser
from pegen.tokenizer import Tokenizer
from pegen_parser import GeneratedParser

profiling_dir = pathlib.Path(__file__).parent


def run_timeit(stmt='pass', setup='pass', number=1000, best=0.0):
    seconds = timeit.timeit(stmt, setup=setup, number=number)
    print("{}: {}s ({}x)".format(stmt, seconds, seconds / (best or seconds)))
    return seconds


def lex_yacc_calc(s: str):
    lexer = SlyCalcLexer()
    parser = SlyCalcParser()
    for expr in s.strip().split('\n'):
        parser.parse(lexer.tokenize(expr))


def pratt_calc(s: str):
    parser = PrattCalcParser()
    for expr in s.strip().split('\n'):
        parser.parse(expr).evaluate()


def tdopy_calc(s: str):
    parser = TdopyCalcParser()
    for expr in s.strip().split('\n'):
        parser.parse(expr).evaluate()


def pegen_calc(s: str):
    for expr in s.strip().split('\n'):
        file = io.StringIO(expr)
        tokengen = tokenize.generate_tokens(file.readline)
        tokenizer = Tokenizer(tokengen)
        parser = GeneratedParser(tokenizer)
        tree = parser.start()


SETUP = 'from __main__ import lex_yacc_calc, pratt_calc, tdopy_calc, pegen_calc, source'
source = ''


def profiling_calc(filename: str, num: int) -> None:
    print(f'\n\n*** Profiling timing calculation with file {filename} ({num} times) ***')
    with open(filename) as f:
        globals()['source'] = f.read()
        best = run_timeit('pratt_calc(source)', setup=SETUP, number=num)
        run_timeit('lex_yacc_calc(source)', setup=SETUP, number=num, best=best)
        run_timeit('tdopy_calc(source)', setup=SETUP, number=num, best=best)
        run_timeit('pegen_calc(source)', setup=SETUP, number=num, best=best)


profiling_calc(str(profiling_dir / 'data/tiny.txt'), 1000)
profiling_calc(str(profiling_dir / 'data/small.txt'), 300)
profiling_calc(str(profiling_dir / 'data/medium.txt'), 100)
profiling_calc(str(profiling_dir / 'data/large.txt'), 10)
