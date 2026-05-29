import unittest
from operator import attrgetter
from pathlib import Path
from textwrap import dedent

from tdopy.meta import MetaGrammar
from tdopy.metalanguages import bnf_grammar, ebnf_grammar
from tdopy.generator import GrammarGenerator


class GeneratorTest(unittest.TestCase):

    @unittest.skip
    def test_xpath30_ebnf_generator(self):
        with (Path(__file__).parent / 'data' / 'xpath30.ebnf').open() as fp:
            ebnf_source = fp.read()
            xp30_meta_grammar = MetaGrammar(ebnf_source, grammar=ebnf_grammar, verbose=False)

        generator = GrammarGenerator(xp30_meta_grammar)
        special_map = {
            'NameStartChar': '(name)',
            'NameChar': '(name)',
            'Literal': '(literal)',
            'Char': '(unicode)',
        }
        symbols = generator.generate_symbols(special_map)
        for v in sorted(list(symbols.values())):
            print(v)


if __name__ == '__main__':
    unittest.main()
