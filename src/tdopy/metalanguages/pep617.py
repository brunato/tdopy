# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.
#
# XML EBNF grammar: https://www.w3.org/TR/xml/#sec-notation
#
import re
import token
from copy import copy
from itertools import count
from typing import Any

from tdopy.token import Token
from tdopy.meta import ValidationContext, TerminalToken, MetaToken, \
    NonTerminalToken, RuleToken, MetaRootToken, FormalGrammar, BaseMetaSymbol

FACTORS = ('(term)', '(name)', '(char)', '(', '[', '&', '!', 'NUMBER', 'FSTRING_MIDDLE',
           'FSTRING_START', 'FSTRING_END', 'FSTRING_SINGLE', 'FSTRING_DOUBLE',
           'TSTRING_MIDDLE', 'TSTRING_START', 'TSTRING_END', 'TSTRING_SINGLE',
           'ENDMARKER', 'NAME', 'NEWLINE', 'STRING', 'INDENT', 'TYPE_COMMENT', 'DEDENT')

def nud_factor(self: MetaToken) -> MetaToken:
    if self.parser.next().symbol in ('*', '+', '?'):
        self.append(self.parser.advance())
        self.occurs = self[-1].symbol

    if self.parser.next().symbol in FACTORS:
        chain = self.parser.expression(self.rbp)
        assert isinstance(chain, MetaToken)
        self.append(chain)
        self.chain = chain
    return self


class PyGrammarToken(TerminalToken):
    """A token for parsing Python grammar tokens."""
    regex = r'\b[A-Z\_]+\b'
    label = 'Python Token'
    value: int

    def advance(self, context: ValidationContext) -> bool:
        print(self, context.pos, context[context.pos])
        if True or self.value == context[context.pos]:

            context.pos +=1
            return True
        return False

    def parse_value(self) -> None:
        try:
            value = int(getattr(token, self.string))
        except AttributeError:
            self.error(NameError, f"Python token {self.string!r} is not defined")
            self.value = 0
        else:
            if not isinstance(value, int):
                self.error(ValueError, f"token.{self.string!r} is not an integer")
            self.value = value


grammar = FormalGrammar(module=__name__)

grammar.symbol('~', bp=35, label='commit alternative', led='infix')
grammar.symbol(')', label='group close')
grammar.symbol(']', label='optional group close')
grammar.symbol('?', label='optional')
grammar.symbol('*', class_name='_ZeroOrMore', label='0 or more repetitions')
grammar.symbol('+', class_name='_OneOrMore', label='1 or more repetitions')

kwargs: dict[str, Any] = dict(bp=15, nud=nud_factor)


grammar.register('ENDMARKER', base=PyGrammarToken, **kwargs)
grammar.register('NAME', base=PyGrammarToken, **kwargs)
grammar.register('NEWLINE', base=PyGrammarToken, **kwargs)
grammar.register('STRING', base=PyGrammarToken, **kwargs)
grammar.register('INDENT', base=PyGrammarToken, **kwargs)
grammar.register('DEDENT', base=PyGrammarToken, **kwargs)
grammar.register('NUMBER', base=PyGrammarToken, **kwargs)
grammar.register('TYPE_COMMENT', base=PyGrammarToken, **kwargs)
grammar.register('FSTRING_MIDDLE', base=PyGrammarToken, **kwargs)
grammar.register('FSTRING_START', base=PyGrammarToken, **kwargs)
grammar.register('FSTRING_END', base=PyGrammarToken, **kwargs)
grammar.register('TSTRING_MIDDLE', base=PyGrammarToken, **kwargs)
grammar.register('TSTRING_START', base=PyGrammarToken, **kwargs)
grammar.register('TSTRING_END', base=PyGrammarToken, **kwargs)


@grammar.bind('.', bp=0, label='concat factor', debug=[(91, 10)])
def nud_dot(self: NonTerminalToken) -> NonTerminalToken:
    return self


@grammar.bind('(term)', bp=15)
class PyGrammarString(TerminalToken):
    label = "string terminal"
    regex = r'\'[^\']*\'|\"[^\"]*\"'

    def advance(self, context: ValidationContext) -> bool:
        pos = context.pos
        if context.string[pos:(pos := pos + len(self.value))] != self.value:
            return False
        context.pos = pos
        return True

    def nud(self: MetaToken) -> MetaToken:
        if self.parser.next().symbol == '.':
            self.append(self.parser.advance())
            self.parser.next().expected(*FACTORS)
            self[:] = self.parser.expression(self.rbp),
            right = self.child(-1, MetaToken)
            if right.occurs != '+':
                right.error(ValueError, '+ occurrence expected')
            right.separator = self
            right.start = self.start
            return right

        elif self.parser.next().symbol in ('*', '+', '?'):
            self.append(self.parser.advance())
            self.occurs = self[-1].symbol

        tk = self.parser.next()
        if tk.symbol in FACTORS:
            chain = self.parser.expression(self.rbp)
            assert isinstance(chain, MetaToken)
            self.append(chain)
            self.chain = chain

        return self


@grammar.bind('(char)', **kwargs)
class PyGrammarCharRange(TerminalToken):
    regex = r'"[.]"\.\.\."[.]\"'
    label = 'character range terminal'
    pattern: re.Pattern[str] = re.compile(r'^$')
    value: str

    def parse_value(self) -> None:
        self.value = self.string
        if ord(self.value[1]) < ord(self.value[-2]):
            self.error(re.error, f"invalid character range {self.value!r}")
        regex = rf"[{re.escape(self.value[1])}-{re.escape(self.value[-2])}]"
        try:
            self.pattern = re.compile(regex)
        except re.error as e:
            self.error(re.error, str(e))

    def advance(self, context: ValidationContext) -> bool:
        if self.pattern.match(context[context.pos]) is not None:
            context.pos +=1
            return True
        return False


@grammar.bind('(name)', **kwargs)
class PyGrammarNonTerminal(NonTerminalToken):
    label = "non-terminal name"
    separator: PyGrammarString | None = None

    def advance(self, context: ValidationContext) -> bool:
        try:
            self.rule.validate(context)
        except SyntaxError:
            return False
        else:
            return True


@grammar.bind('(', lbp=70, rbp=15, label='group open')
class PyGrammarGroup(MetaToken):
    label = 'group open'
    chain: MetaToken | None
    separator: PyGrammarString | None = None

    def nud(self) -> Token:
        self[:] = self.parser.expression(rbp=self.rbp),
        self.append(self.parser.advance(')'))
        return nud_factor(self)

    def validate(self, context: ValidationContext) -> None:
        child: MetaToken | None = self.child(0, MetaToken)
        assert child is not None

        for n in count():
            pos = context.pos
            try:
                child.validate(context)
            except SyntaxError:
                context.pos = pos
                if not n and self.occurs in ('', '+'):
                    raise
                break
            else:
                if self.occurs in ('', '?'):
                    break

        if (child := self.chain) is not None:
            child.validate(context)


@grammar.bind('[', lbp=70, rbp=15, label='group open')
class PyGrammarOptionalGroup(MetaToken):
    label = 'optional group open'
    chain: MetaToken | None
    occurs = '?'

    def nud(self) -> Token:
        self[:] = self.parser.expression(rbp=self.rbp),
        self.append(self.parser.advance(']'))

        tk = self.parser.next()
        if tk.symbol in FACTORS:
            chain = self.parser.expression(self.rbp)
            assert isinstance(chain, MetaToken)
            self.append(chain)
            self.chain = chain
        return self

    def validate(self, context: ValidationContext) -> None:
        pos = context.pos
        try:
            self.child(0, MetaToken).validate(context)
        except SyntaxError:
            context.pos = pos

        if (child := self.chain) is not None:
            child.validate(context)


@grammar.bind('|', bp=50) # , led='infix')
class PyGrammarUnion(MetaToken):
    label = 'union operator'

    def nud(self) -> Token:
        op = self.parser.expression(rbp=self.rbp)
        breakpoint()
        if self.parser.next().symbol != '|':
            return op
        return self.led(op)

    def led(self, left: 'Token') -> 'Token':
        self[:] = left, self.parser.expression(rbp=self.rbp)
        return left

    def validate(self, context: ValidationContext) -> None:
        pos = context.pos
        try:
            self.child(0, MetaToken).validate(context)
        except SyntaxError:
            context.pos = pos
            try:
                self.child(1, MetaToken).validate(context)
            except SyntaxError:
                context.pos = pos
                raise SyntaxError(f' - {self}: invalid at {context}') from None


@grammar.bind('&', bp=45, nud='prefix')
class PyGrammarPositiveLookahead(MetaToken):
    label = 'positive lookahead operator'

    def validate(self, context: ValidationContext) -> None:
        try:
            self.child(0, MetaToken).validate(copy(context))
        except SyntaxError:
            raise SyntaxError(f' - {self}: invalid at {context}') from None


@grammar.bind('!', bp=45, nud='prefix')
class PyGrammarNegativeLookahead(MetaToken):
    label = 'negative lookahead operator'

    def validate(self, context: ValidationContext) -> None:
        try:
            self.child(1, MetaToken).validate(copy(context))
        except SyntaxError:
            return
        else:
            raise SyntaxError(f' - {self}: invalid at {context}') from None


grammar.comment('#', label='comment', stop=('(eol)',), nud='nullary', led='postfix_skip')


@grammar.bind('(eol)', lbp=90, rbp=15)
def led_eol(self: Token, left: Token) -> Token:
    if self.parser.next().symbol == '|':
        return left
        self.parser.advance()
    return left


@grammar.bind('(eol)')
def nud_eol(self: Token) -> Token:
    if self.parser.next().symbol == '|':
        tk = self.parser.advance()
        left = self.parser.expression(rbp=50)
        if self.parser.current().symbol == '|':
            right = self.parser.expression(rbp=self.parser.current().rbp)
            tk.append(left)
            tk.append(right)
            return tk
        else:
            return left

    return self


@grammar.bind(':', bp=40)
class PyGrammarRule(RuleToken):
    label = 'grammar rule'


@grammar.bind('(root)', bp=15)
class PyGrammarRoot(MetaRootToken):
    label = 'grammar root'
    stop = (':', '#', '(eol)')


print(grammar.get_tableview())