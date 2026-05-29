# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.
#
# XML EBNF grammar: https://www.w3.org/TR/xml/#sec-notation
#
import re
from itertools import count

from tdopy.token import Token
from tdopy.bases import CommentToken
from tdopy.meta import ValidationContext, TerminalToken, MetaToken, \
    NonTerminalToken, RuleToken, MetaRootToken, FormalGrammar


def nud_factor(self: MetaToken) -> MetaToken:
    if self.parser.next().symbol in ('*', '+', '?'):
        self.append(self.parser.advance())
        self.occurs = str(self[-1].symbol)

    if self.parser.next().symbol in ('(term)', '(name)', '(hex)', '(char)', '('):
        chain = self.parser.expression(self.rbp)
        assert isinstance(chain, MetaToken)
        self.append(chain)
        self.chain = chain
    return self


grammar = FormalGrammar(module=__name__)
grammar.comment('/*', rbp=120, label='comment', stop=('*/',))
grammar.symbol('*/', label='comment end')
grammar.symbol(')', label='group close')
grammar.symbol('?', label='optional')
grammar.symbol('*', class_name='_ZeroOrMore', label='0 or more repetitions')
grammar.symbol('+', class_name='_OneOrMore', label='1 or more repetitions')


@grammar.bind('(term)', bp=15, nud=nud_factor)
class XmlEBNFString(TerminalToken):
    label = 'string terminal'
    regex = r'\'[^\']*\'|\"[^\"]*\"'

    ws_explicit: bool = False
    """Whitespace character: /* ws: explicit */"""

    leading_lone_slash: bool = False
    """Leading slash: /* xgc: leading-lone-slash */"""

    def advance(self, context: ValidationContext) -> bool:
        pos = context.pos
        if self.ws_explicit:
            if context[pos:pos + len(self.value)] != self.value:
                return False
            context.advance(self, pos + len(self.value))
            return True

        while len(context) > pos and context[pos].isspace():
            pos += 1
        if context[pos:pos + len(self.value)] != self.value:
            return False
        pos += len(self.value)
        while len(context) > pos and context[pos].isspace():
            pos += 1
        context.advance(self, pos)
        return True


@grammar.bind('(hex)', bp=15)
class XmlEBNFHexCode(TerminalToken):
    regex = r'\#x[0-9A-Fa-f]+'
    label = 'hex code terminal'
    value: str
    nud = nud_factor
    ws_explicit: bool = False

    def parse_value(self) -> None:
        self.value = chr(int(self.string.replace('#', '0'), base=16))

    def advance(self, context: ValidationContext) -> bool:
        pos = context.pos
        if self.ws_explicit:
            if context[pos] != self.value:
                return False
            context.advance(self, pos + 1)
            return True

        while len(context) > pos and context[pos].isspace():
            pos += 1
        if context[pos] != self.value:
            return False
        pos += 1
        while len(context) > pos and context[pos].isspace():
            pos += 1
        context.advance(self, pos)
        return True


@grammar.bind('(char)', bp=15, nud=nud_factor)
class XmlEBNFCharClass(TerminalToken):
    regex = r'\[[^\]]+\]'
    label = 'character class terminal'
    pattern: re.Pattern[str] = re.compile(r'^$')
    ws_explicit: bool = False
    value: str

    def parse_value(self) -> None:
        self.value = self.string
        if '#' not in self.string:
            regex = self.string
        else:
            parts = self.string[1:-1].rstrip('^').split('-')
            for k in range(len(parts)):
                if parts[k].startswith('#x'):
                    digits = parts[k][2:]
                    match len(digits):
                        case 1 | 2:
                            parts[k] = f'\\x{"0" * (2 - len(digits))}{digits}'
                        case 3 | 4:
                            parts[k] = f'\\u{"0" * (4 - len(digits))}{digits}'
                        case 5 | 6 | 7 | 8:
                            parts[k] = f'\\U{"0" * (8 - len(digits))}{digits}'
                        case _:
                            continue

            if self.string.startswith('[^'):
                regex = f"[^{'-'.join(parts)}]"
            else:
                regex = f"[{'-'.join(parts)}]"

        try:
            self.pattern = re.compile(regex)
        except re.error as e:
            self.error(re.error, str(e))

    def advance(self, context: ValidationContext) -> bool:
        pos = context.pos
        if self.ws_explicit:
            if self.pattern.match(context[pos]) is None:
                return False
            context.advance(self, pos + 1)
            return True

        while len(context) > pos and context[pos].isspace():
            pos += 1
        if self.pattern.match(context[pos]) is None:
            return False
        pos += 1
        while len(context) > pos and context[pos].isspace():
            pos += 1
        context.advance(self, pos)
        return True


@grammar.bind('(name)', bp=15, nud=nud_factor)
class XmlEBNFNonTerminal(NonTerminalToken):
    label = 'non terminal'

    def advance(self, context: ValidationContext) -> bool:
        start_pos = context.pos
        try:
            self.rule.validate(context)
        except SyntaxError:
            return False
        else:
            return True


@grammar.bind('(', lbp=70, rbp=15, label='group open')
class XmlEBNFGroup(MetaToken):
    label = 'group operator'
    chain: MetaToken | None

    def nud(self) -> Token:
        self[:] = self.parser.expression(rbp=self.rbp),
        self.append(self.parser.advance(')'))
        return nud_factor(self)

    def is_emptiable(self) -> bool:
        return (self.occurs in ('*', '?') or
                self.occurs == '' and self.child(0, MetaToken).is_emptiable()) \
            and (self.chain is None or self.chain.is_emptiable())

    def validate(self, context: ValidationContext) -> None:
        child: MetaToken | None = self.child(0, MetaToken)
        assert child is not None

        for n in count():
            try:
                child.validate(context)
            except SyntaxError:
                if not n:
                    if self.occurs == '+' or self.occurs == '' and not child.is_emptiable():
                        raise
                break
            else:
                if self.occurs in ('', '?'):
                    break

        if (chain := self.chain) is not None:
            chain.validate(context)


@grammar.bind('|', bp=50, led='infix')
class XmlEBNFUnion(MetaToken):
    label = 'union operator'

    def is_emptiable(self) -> bool:
        return self.child(0, MetaToken).is_emptiable() or self.child(1, MetaToken).is_emptiable()

    def validate(self, context: ValidationContext) -> None:
        start_pos = context.pos
        left = self.child(0, MetaToken)
        right = self.child(1, MetaToken)

        try:
            left.validate(context)
        except SyntaxError:
            context.pos = start_pos
            try:
                right.validate(context)
            except SyntaxError:
                context.pos = start_pos
                raise SyntaxError(f' - {self}: invalid at {context}') from None
        else:
            left_pos = context.pos
            context.pos = start_pos
            try:
                right.validate(context)
            except SyntaxError:
                context.pos = left_pos
            else:
                if context.pos < left_pos:
                    context.pos = left_pos


    def validate2(self, context: ValidationContext) -> None:
        start_pos = left_pos = right_pos = context.pos
        left = self.child(0, MetaToken)
        right = self.child(1, MetaToken)

        try:
            left.validate(context)
        except SyntaxError:
            context.pos = start_pos
            try:
                right.validate(context)
            except SyntaxError:
                context.pos = start_pos
                raise SyntaxError(f' - {self}: invalid at {context}') from None
        else:
            left_pos = context.pos
            context.pos = start_pos
            try:
                right.validate(context)
            except SyntaxError:
                context.pos = left_pos
            else:
                if context.pos < left_pos:
                    context.pos = left_pos


@grammar.bind('-', bp=45, led='infix')
class XmlEbnfDifference(MetaToken):
    label = 'difference operator'

    def is_emptiable(self) -> bool:
        return self.child(0, MetaToken).is_emptiable()

    def validate(self, context: ValidationContext) -> None:
        start_pos = context.pos
        left = self.child(0, MetaToken)
        right = self.child(1, MetaToken)

        try:
            left.validate(context)
        except SyntaxError:
            context.pos = start_pos
            context.invalid(self)

        negative_context = ValidationContext(context.string, start_pos)
        try:
            right.validate(negative_context)
        except SyntaxError:
            pass
        else:
            negative_context.forward(right, start_pos, invert=True)
            context.pos = negative_context.pos

@grammar.bind('(eol)', lbp=90, rbp=15)
def led_eol(self: Token, left: Token) -> Token:
    return left


@grammar.bind('(eol)')
def nud_eol(self: Token) -> Token:
    return self


@grammar.bind('::=', bp=40)
class XmlEBNFRule(RuleToken):
    label = 'XML EBNF grammar rule'


@grammar.bind('(root)', bp=15)
class XmlEBNFRoot(MetaRootToken):
    label = 'XML EBNF grammar root'
    stop = ('::=', '/*', '(eol)')

    def nud(self) -> 'XmlEBNFRoot':
        super().nud()
        rule: None | XmlEBNFRule = None

        for child in self:
            if isinstance(child, XmlEBNFRule):
                rule = child
            elif isinstance(child, CommentToken):
                if child.value == '/* ws: explicit */' and rule is not None:
                    for tk in rule.iter():
                        if isinstance(tk, (XmlEBNFString, XmlEBNFHexCode, XmlEBNFCharClass)):
                            tk.ws_explicit = True
                elif child.value == '/* xgc: leading-lone-slash */' and rule is not None:
                    for tk in rule.iter():
                        if isinstance(tk, XmlEBNFString) and tk.value == '/':
                            tk.leading_lone_slash = True

        return self
