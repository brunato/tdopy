#
# Copyright (c), 2026, Davide Brunato.
# All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the present
# distribution, or http://opensource.org/licenses/MIT.
#
# @author Davide Brunato <davide.brunato@gmail.com>
#
from tdop import Token, Parser
import re


class PrattCalcParser(Parser):
    @classmethod
    def create_tokenizer(cls, symbol_table):
        return re.compile(
            r'INCOMPATIBLE | (\d+) | (UNKNOWN|[+\-*/)(]) | (\w+) | (\S)| \s+',
            flags=re.VERBOSE
        )


infix = PrattCalcParser.infix
method = PrattCalcParser.method

PrattCalcParser.literal('(integer)')
PrattCalcParser.register('(name)')
PrattCalcParser.register(')', bp=100)


@method(infix('+', bp=40))
def evaluate_plus(self, context=None):
    return self[0].evaluate(context) + self[1].evaluate(context)


@method(infix('-', bp=40))
def evaluate_minus(self, context=None):
    return self[0].evaluate(context) - self[1].evaluate(context)


@method(infix('*', bp=50))
def evaluate_mul(self, context=None):
    return self[0].evaluate(context) * self[1].evaluate(context)


@method(infix('/', bp=50))
def evaluate_div(self, context=None):
    return self[0].evaluate(context) / self[1].evaluate(context)


@method('+')
@method('-')
def nud__plus_minus_operators(self):
    self[:] = self.parser.expression(rbp=70),
    return self


@method('(', bp=90)
def nud__parenthesized_expr(self):
    self[:] = self.parser.expression(),
    self.parser.advance(')')
    return self


@method('(')
def evaluate__parenthesized_expr(self, context=None):
    return self[0].evaluate(context)


if __name__ == '__main__':

    parser = PrattCalcParser()

    expressions = (
        '5 + 9',
        '5 - 9',
        '5 * 9',
        '5 / 9',
        '5 / 2',
        '5 / 3',
        '5 / 4',
        '5 / 5 + 9',
        '(5 / (5 + 9))',
        '(5 / (5 + 9)) + (5 / (15 + 9))',
    )

    while True:
        for expr in expressions:
            if '\n' in expr:
                breakpoint()
            root = parser.parse(expr)
            print(f"{expr} = {root.evaluate()}")
