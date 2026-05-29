# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.

from collections.abc import Iterator
from enum import unique
from itertools import count, dropwhile
from typing import cast

from tdopy.exceptions import GrammarError
from tdopy.token import Token, nud_nullary
from tdopy.symbol import SymbolEnum, END_SYMBOL, SymbolRegistry
from tdopy.bases import EolToken, CommentToken, SpaceToken, UnknownToken, \
    LiteralToken, StringToken
from tdopy.grammar import Grammar
from tdopy.tokenizer import SourceType
from tdopy.parsers import Parser
from tdopy.utils import shorten


class ValidationContext:
    """
    A generic context for validating a source string. It tracks the position in
    the source string as the status of the validation process (string[0:pos] is
    validated, string[pos:] is not validated yet).

    :param string: the source string to validate.
    :param pos: the current position in the source string of the validation process.
    :param verbose: if set with `True` displays debug information.
    """
    def __init__(self, string: str, pos: int = 0, verbose: bool = False) -> None:
        self.string = string
        self.positions: list[int] = []
        self.verbose = verbose
        self.pos = pos
        self.rule: 'RuleToken | None' = None
        self.last_advance: 'RuleToken | None' = None

    def __str__(self) -> str:
        return 'line {}, column {}: {!r}'.format(*self.line())

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}({shorten(self.string, 20)!r}, pos={self.pos!r})'

    def __len__(self) -> int:
        return len(self.string)

    def __iter__(self) -> Iterator[str]:
        return iter(self.string)

    def __getitem__(self, index: int | slice) -> str:
        return self.string[index]

    def copy(self) -> 'ValidationContext':
        context = object.__new__(ValidationContext)
        context.string = self.string
        context.positions = self.positions[:]
        context.rule = None
        context.last_advance = None
        context.verbose = False
        return context

    @property
    def pos(self) -> int:
        return self.positions[-1]

    @pos.setter
    def pos(self, value: int) -> None:
        if value < 0:
            raise ValueError('value must be a positive integer')
        while self.positions and self.positions[-1] >= value:
            self.positions.pop()
        self.positions.append(value)

    def advance(self, token: 'MetaToken', pos: int) -> None:
        if self.pos >= pos:
            raise ValueError(f"'pos' must be greater than current position {self.pos}: {pos}")
        if pos > len(self.string):
            raise ValueError("'pos' must be less or equal than length")
        self.positions.append(pos)
        if self.verbose:
            if self.rule is not None and self.rule is not self.last_advance:
                self.last_advance = self.rule
                print(f'Rule {self.rule}')
            print(f'  - {token.describe()}: advance to {self.pos}: {self[:self.pos]!r}')

    def forward(self, token: 'MetaToken', pos: int, invert: bool = False) -> None:
        best = -1
        for end_pos in dropwhile(lambda x: x > pos, self.positions):
            context = ValidationContext(self.string[:end_pos], pos)
            try:
                token.validate(context)
            except SyntaxError:
                if invert:
                    best = end_pos
            else:
                if not invert:
                    best = end_pos
        else:
            if best > 0:
                while self.positions and self.positions[-1] > best:
                    self.positions.pop()
            if best > pos and self.verbose:
                print(f'  - {token.describe()}: forward to {self.pos}: {self[:self.pos]!r}')
            if best < pos:
                self.invalid(token)

    def backtrack(self, token: 'MetaToken', pos: int) -> None:
        while self.positions and self.positions[-1] >= pos:
            backtrack_pos = self.positions[-1]
            try:
                token.validate(self)
            except StopIteration:
                while self.positions and self.positions[-1] >= backtrack_pos:
                    self.positions.pop()
            else:
                if self.verbose and self.positions[-1] < pos:
                    print(f'  - {token.describe()}: backtrack to {self.pos}: {self[:self.pos]!r}')
                return
        else:
            if not self.positions:
                self.positions.append(pos)
            self.invalid(token)

    def invalid(self, token: 'MetaToken', message: str = '') -> None:
        message = message or repr(self.string[self.pos:])
        raise SyntaxError(f'{token.describe()}: invalid at {self.pos}: {message}')

    def is_ended(self) -> bool:
        return self.pos >= len(self)

    def line(self) -> tuple[int, int, str]:
        start = 0
        line_num = 1
        end = len(self)

        for pos, s in enumerate(self.string, start=1):
            if s == '\n':
                if pos >= self.pos:
                    end = pos
                    break
                line_num += 1
                start = pos + 1

        col = self.pos - start + 1
        return line_num, col, self.string[self.pos:end]


class MetaToken(Token):
    """
    A token for formal languages that can be used to validate a string,
    tracking occurs and a chain of meta-tokens.
    """
    occurs: str = ''
    """Occurrences of the grammar token, can be '', '?', '*' or '+'."""

    chain: 'MetaToken | None' = None
    """Defined a parsing time by nud() if the meta-token has a chain to check next. """

    def __str__(self) -> str:
        return f'{shorten(self.string, 32) + self.occurs!r} {self.label}'

    def __repr__(self) -> str:
        return super().__repr__() + self.occurs

    @property
    def root(self) -> 'MetaRootToken':
        root = self.parser.root
        assert isinstance(root, MetaRootToken)
        return root

    def is_emptiable(self) -> bool:
        return self.occurs in ('*', '?') and (self.chain is None or self.chain.is_emptiable())

    def advance(self, context: ValidationContext) -> bool:
        """Try to advance validation. In case of failure, return False, True otherwise."""
        raise NotImplementedError(f"advance() not implemented for {self.__class__.__name__}")

    def validate(self, context: ValidationContext) -> None:
        pos = context.pos
        chain = self.chain

        for n in count():
            if context.is_ended() or not self.advance(context):
                if not n and not self.is_emptiable():
                    if self.occurs == '+':
                        context.invalid(self, f"{self!r} is not emptiable.")
                    elif self.occurs == '':
                        if not isinstance(self, NonTerminalToken) or not self.rule.is_emptiable():
                            context.invalid(self, f"{self!r} is not emptiable.")
                break
            if self.occurs in ('', '?'):
                break
            if chain is not None:
                chain_pos = context.pos
                try:
                    chain.validate(context)
                except SyntaxError:
                    context.pos = chain_pos
                else:
                    return

        if chain is not None:
            context.backtrack(chain, pos)


class TerminalToken(MetaToken):
    label = 'terminal'
    nud = nud_nullary
    value: str

    def parse_value(self) -> None:
        self.value = self.string[1:-1]

    def get_children(self) -> Iterator[MetaToken]:
        child = self.chain
        while child:
            if not isinstance(child, NonTerminalToken):
                yield child
            else:
                yield child
                for tk in child.iter():
                    if isinstance(tk, TerminalToken):
                        yield tk
            child = child.chain


class NonTerminalToken(MetaToken):
    label = 'non-terminal'
    regex = r'[a-zA-Z_][a-zA-Z0-9_]*'
    value: str

    def parse_value(self) -> None:
        self.value = self.string

    @property
    def name(self) -> str:
        return self.value

    @property
    def rule(self) -> RuleToken:
        return self.root.value[self.value]

    def is_emptiable(self) -> bool:
        return (self.occurs in ('*', '?') or self.occurs == '' and self.rule.is_emptiable()) \
            and (self.chain is None or self.chain.is_emptiable())


class RuleToken(MetaToken):
    label = 'rule'
    value: str

    def __str__(self) -> str:
        return f'{self.name!r} {self.label} at {self.position}'

    @property
    def name(self) -> str:
        return self.value

    @property
    def identifier(self) -> NonTerminalToken:
        return self.child(0, NonTerminalToken)

    @property
    def expression(self) -> MetaToken:
        return self.child(1, MetaToken)

    def led(self, left: Token) -> 'RuleToken':
        if not isinstance(left, NonTerminalToken):
            self.error(TypeError, f"a non-terminal is required left operand of {self!r}")
        self.value = left.value
        self[:] = left, self.parser.expression(rbp=self.rbp)
        return self

    def is_emptiable(self) -> bool:
        return self.expression.is_emptiable()

    def validate(self, context: ValidationContext) -> None:
        pos = context.pos
        rule = context.rule
        context.rule = self
        try:
            self.expression.validate(context)
        except SyntaxError:
            context.pos = pos
            raise
        finally:
            context.rule = rule


class MetaRootToken(MetaToken):
    value: dict[str, RuleToken]

    def __str__(self) -> str:
        return self.label

    def parse_value(self) -> None:
        self.value = {}

    @property
    def rules(self) -> dict[str, RuleToken]:
        return self.value

    def nud(self) -> 'MetaRootToken':
        self.clear()
        self.value.clear()

        while (token := self.parser.next()).symbol is not END_SYMBOL:
            if token.symbol == BaseMetaSymbol.EOL:
                self.parser.advance()
            else:
                token = self.parser.expression(rbp=self.rbp)
                token.expected(*self.stop)
                if token.symbol != BaseMetaSymbol.EOL:
                    self.append(token)

        self.value.clear()
        for tk in self:
            if isinstance(tk, RuleToken):
                self.value[tk[0].value] = tk
        return self

    def validate(self, context: ValidationContext) -> None:
        if self.parser.verbose:
            print(f"{self}: validating {context}")

        for tk in self:
            if isinstance(tk, RuleToken):
                try:
                    tk.validate(context)
                except SyntaxError:
                    continue
                else:
                    if context.is_ended():
                        break
        else:
            raise SyntaxError(f'{self}: invalid {context}')


@unique
class BaseMetaSymbol(SymbolEnum):
    SYMBOL = '(symbol)', MetaToken
    TERMINAL = '(term)', TerminalToken
    NON_TERMINAL = '(name)', NonTerminalToken
    RULE = '(rule)', RuleToken
    ROOT = '(root)', MetaRootToken
    EOL = '(eol)', EolToken
    COMMENT = '(comment)', CommentToken
    SPACE = '(space)', SpaceToken
    UNKNOWN = '(unknown)', UnknownToken
    LITERAL = '(literal)', LiteralToken
    STRING = '(string)', StringToken


class FormalGrammar(Grammar):
    """A grammar for defining meta-languages."""
    base_symbols = SymbolRegistry(BaseMetaSymbol)


class MetaGrammar:
    """
    A class that produce an AST tha can be used to generate other grammars. In
    this case the Pratt parser is used by composition, because the focus is in
    the meta-grammar itself, which objects are used by generators for creating
    other grammars or code for building grammars and parsers.

    :param source: the formal definition in the meta-language, typically a \
    definition of another language.
    :param grammar: the meta-language grammar to use for parsing the source.
    :param default: default rule to use for starting validation o generation of \
    symbols and code.
    :param verbose: if True the meta

    """
    def __init__(self,
                 source: str, *,
                 grammar: Grammar,
                 default: str | None = None,
                 verbose: bool = False) -> None:

        if not isinstance(grammar, FormalGrammar):
            raise TypeError(f"'grammar' argument must be a FormalGrammar, not {type(grammar)}")
        if not isinstance(source, str):
            raise TypeError("'source' argument must be a string")

        self.grammar = grammar
        self._source = source
        self._default = default
        self.parser = Parser(source, grammar=grammar, verbose=verbose)

        root = self.parser.parse()
        assert isinstance(root, MetaRootToken)
        self.root = root

    def rule(self, name: str | None = None) -> RuleToken:
        """
        Returns the rule with the given name. If no name is given returns the default
        rule, whenever set, otherwise returns the first rule of the grammar.
        """
        if name is None:
            name = self._default

        if name is None:
            for tk in self.root:
                if isinstance(tk, RuleToken):
                    return tk
            else:
                raise GrammarError(f'no rule found in {self!r}')
        elif name in self.root.value:
            return self.root.value[name]
        else:
            raise GrammarError(f"no rule named '{name}' in {self!r}")

    def validate(self, source: SourceType, start: str | None = None) -> None:
        """
        Validates the source against the rules associated with this grammar.

        :param source: the source to validate.
        :param start: the rule at which to start validating. If not given use the \
        default rule or the first rule of the grammar.
        """
        if not isinstance(source, str):
            with open(source, 'r') as f:
                source = f.read()
        if not source:
            raise SyntaxError('no source')

        context = ValidationContext(source, verbose=self.parser.verbose)
        if start:
            self.rule(start).validate(context)
            if not context.is_ended():
                context.invalid(self.rule(start))
        else:
            self.root.validate(context)

    def verify(self) -> None:
        """Verify the meta-language, raising an error if it isn't complete."""
        missing = []
        for k, v in self.root.value.items():
            for tk in v[1].iter('(name)'):
                if tk.value not in self.root.value and tk.value not in missing:
                    missing.append(tk.value)
        if missing:
            raise GrammarError(f"{self!r} has missing definitions: {missing!r}")

    def bfs_visit(self, start: str | None = None, exclude: tuple[str, ...] = ()) \
            -> Iterator[list[RuleToken]]:
        """
        Visit the grammar rules from a start definition unsing a breadth-first search
        algorithm. The visit could be partial if the grammar is not complete and valid
        or if the starting rule is not the root of the grammar.

        :param start: the name of the rule to use for starting the visit. \
        If no name is given the default rule set for the grammar is used.
        :param exclude: the rules to exclude from the visit.
        """
        start_rule = self.rule(start)
        current: list[RuleToken] = [start_rule]
        missing = set(self.root.rules) - {start_rule.name}
        yield current

        while current:
            rules: list[RuleToken] = []
            for rule in current:
                if rule.name in exclude:
                    continue

                for tk in rule.expression.iter('(name)'):
                    if isinstance(tk, NonTerminalToken) and tk.name in missing:
                        if tk.name not in exclude:
                            rules.append(self.root.rules[tk.name])
                        missing.remove(tk.name)
            yield rules
            current = rules

    def dfs_visit(self, start: str | None = None, exclude: tuple[str, ...] = ()) \
            -> Iterator[RuleToken]:
        """
        Visit the grammar rules from a start definition unsing a breadth-first search
        algorithm. The visit could be partial if the grammar is not complete and valid
        or if the starting rule is not the root of the grammar.

        :param start: the starting rule to use for the visit.
        :param exclude: the rules to exclude from the visit.
        """
        current: list[Iterator[NonTerminalToken]]

        start_rule = self.rule(start)
        current = [(tk for tk in start_rule.expression.iter('(NAME)')
                    if isinstance(tk, NonTerminalToken))]
        missing = set(self.root.rules)

        while current:
            for tk in current[-1]:
                if not isinstance(tk, NonTerminalToken):
                    continue
                elif tk.name in exclude or tk.name not in missing:
                    continue

                rule = self.root.rules[tk.name]
                yield rule
                missing.remove(tk.name)

                current.append(
                    cast(Iterator[NonTerminalToken], rule.expression.iter('(NAME)'))
                )

            current.pop()
