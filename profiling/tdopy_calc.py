#
# Copyright (c), 2026, Davide Brunato.
# All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the present
# distribution, or http://opensource.org/licenses/MIT.
#
# @author Davide Brunato <davide.brunato@gmail.com>
#
from tdopy.grammar import Grammar
from tdopy.parsers import ContextParser

calc_grammar = Grammar()

calc_grammar.register('(literal)')
calc_grammar.register('(name)')
calc_grammar.symbol(')', bp=100, led='postfix')
calc_grammar.infix('+', bp=40)
calc_grammar.infix('-', bp=40)
calc_grammar.infix('*', bp=50)
calc_grammar.infix('/', bp=50)


@calc_grammar.bind('+')
def evaluate_plus(self):
    if len(self) == 1:
        return self[0].evaluate()
    return self[0].evaluate() + self[0].evaluate()


@calc_grammar.bind('-')
def evaluate_minus(self):
    if len(self) == 1:
        return -self[0].evaluate()
    return self[0].evaluate() - self[0].evaluate()


@calc_grammar.bind('*')
def evaluate_mul(self):
    return self[0].evaluate() * self[0].evaluate()


@calc_grammar.bind('/')
def evaluate_div(self):
    return self[0].evaluate() / self[0].evaluate()


@calc_grammar.bind('+')
@calc_grammar.bind('-')
def nud__plus_minus_operators(self):
    self[:] = self.parser.expression(rbp=70),
    return self


@calc_grammar.bind('(', bp=90, label='parenthesized expression')
def nud__parenthesized_expr(self):
    self[:] = self.parser.expression(),
    if self.parser.next().value == ')':
        self.parser.advance(')')
    return self


@calc_grammar.bind('(')
def evaluate__parenthesized_expr(self):
    return self[0].evaluate()


class TdopyCalcParser(ContextParser):
    grammar = calc_grammar


if __name__ == '__main__':

    parser = TdopyCalcParser()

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
