# Copyright (c), 2026, Davide Brunato. All rights reserved.
# This file is distributed under the terms of the MIT License.
# See the file 'LICENSE' in the root directory of the project.
#
# BNF (Backus Normal Form or Backus Naur Form) grammar
#
from tdopy.token import Token
from tdopy.meta import TerminalToken, MetaToken, MetaRootToken, NonTerminalToken, \
    RuleToken, FormalGrammar

grammar = FormalGrammar(module=__name__)
grammar.register('(eol)')


@grammar.bind('(term)')
class BNFTerminal(TerminalToken):
    regex = r"""'[^']*'|"[^"]*\""""
    lbp = 30
    rbp = 29

    def __str__(self) -> str:
        return f"{self.string} terminal symbol"

    def led(self, left: Token) -> 'BNFTerminal':
        self[:] = left,
        if self.parser.next().symbol in ('(name)', '(term)', '|'):
            self.append(self.parser.expression(self.rbp))
        return self


@grammar.bind('(name)', nud='nullary')
class BNFNonTerminal(NonTerminalToken):
    regex = r'\<[^\d\W][a-zA-Z0-9\-]*\>'
    lbp = 30
    rbp = 29

    def __str__(self) -> str:
        return f"{self.string} non-terminal symbol"

    def parse_value(self) -> None:
        self.value = '\n' if self.string == "<EOL>" else self.string[1:-1]

    def led(self, left: Token) -> 'BNFNonTerminal':
        self[:] = left,
        if self.parser.next().symbol in ('(name)', '(term)', '|'):
            self.append(self.parser.expression(self.rbp))
        return self


@grammar.bind('::=')
class BNFRule(RuleToken):
    lbp = 80
    rbp = 0

    def led(self, left: Token) -> 'BNFRule':
        if not isinstance(left, BNFNonTerminal):
            self.error(TypeError, "rule symbol must be a non-terminal")
        if left.string == "<EOL>":
            self.error(ValueError, "rule symbol cannot be <EOL>")
        self.value = left.value
        self[:] = left, self.parser.expression(rbp=self.rbp)
        return self


@grammar.bind('|', bp=20, led='infix', nud='nullary')
class BNFUnion(MetaToken):
    label = 'BNF union operator'


@grammar.bind('(root)')
class BNFMetaGrammar(MetaRootToken):
    label = 'BNF meta-grammar root'
    stop = ('::=', '(eol)',)

    def evaluate(self) -> dict[str, RuleToken]:
        self.value.clear()
        rule: BNFRule | Token
        for rule in self:
            if not isinstance(rule, BNFRule):
                raise TypeError(f"expected BNFRule, got {type(rule)}")
            elif rule.value is None:
                raise SyntaxError("rule has no value")
            elif rule.value not in self.value:
                self.value[rule.value] = rule
            else:
                raise SyntaxError(f"duplicated rule {rule.value!r}")

        if self.verbose:
            print(f'defined rules: {list(self.value.keys())}')
            for rule in self.value.values():
                for tk in rule.iter('(name)'):
                    if tk.string != "<EOL>" and tk.string not in self.value:
                        print(f"{rule} is undefined")

        return self.value


grammar.freeze()
