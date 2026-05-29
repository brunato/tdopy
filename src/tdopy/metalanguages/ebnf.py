# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.
#
# ISO-14977 EBNF grammar: https://www.iso.org/obp/ui/en/#iso:std:iso-iec:14977:ed-1:v1:en
#
from tdopy.token import Token
from tdopy.symbol import END_SYMBOL
from tdopy.meta import MetaRootToken, NonTerminalToken, RuleToken, FormalGrammar


grammar = FormalGrammar(module=__name__)
grammar.comment('(*', bp=100, label='EBNF comment', stop=('*)',))
grammar.infix('|', bp=30, label='EBNF alternation')
grammar.infix(',', bp=40, label='EBNF concatenation')
grammar.symbol(';')
grammar.symbol('*)', label='EBNF comment end')
grammar.symbol(')', nud='nullary')
grammar.symbol(']', nud='nullary')
grammar.symbol('}', nud='nullary')


@grammar.bind('(term)', label='EBNF terminal', regex = r'\'[^\']*\'|\"[^\"]*\"')
@grammar.bind('(name)', label='EBNF identifier')
def nud_terminal_non_terminal(self: Token) -> Token:
    if self.parser.next().symbol in ('(term)', '(name)'):
        self[:] = self.parser.expression(self.rbp),
    return self


@grammar.bind('(', bp=90, lable='EBNF grouping')
@grammar.bind('[', bp=90, label='EBNF optional operator')
@grammar.bind('{', bp=90, label='EBNF repetition operator')
def led_common(self: Token, left: Token) -> Token:
    self[:] = left, self.parser.expression(rbp=self.rbp), self.parser.expression()
    return self


@grammar.bind('=', bp=10)
class EBNFDefinition(RuleToken):
    label = 'EBNF definition'

    def led(self, left: Token) -> 'EBNFDefinition':
        if not isinstance(left, NonTerminalToken):
            self.error(TypeError, f"a non-terminal is required at left of {self}")
        self[:] = left, self.parser.expression(rbp=self.rbp)
        return self


@grammar.bind('.', label='EBNF terminator', bp=20, nud='nullary')
def led_terminator(self: Token, left: Token) -> Token:
    if self.parser.next().symbol in ('(term)', '(name)'):
        left.append(self)
    if self.parser.next().symbol is END_SYMBOL:
        return self.parser.advance()
    return self


@grammar.bind('(root)')
class EBNFMetaGrammarToken(MetaRootToken):
    """List of ISO EBNF definitions."""
    label = 'ISO EBNF grammar'
