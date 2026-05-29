import unittest

from tdopy.symbol import Symbol
from tdopy.bases import BaseSymbol
from tdopy.meta import BaseMetaSymbol


class SymbolsTest(unittest.TestCase):

    def test_eq_operator(self):
        self.assertEqual(Symbol('foo'), Symbol('foo'))
        self.assertNotEqual(Symbol('(foo)'), Symbol('foo'))
        self.assertEqual(Symbol('(foo)'), Symbol('(foo)'))
        self.assertNotEqual(Symbol('(foo)'), BaseSymbol('(root)'))
        self.assertEqual(BaseSymbol('(root)'), BaseSymbol('(root)'))
        self.assertEqual(BaseSymbol('(root)'), BaseSymbol('(root)'))
        self.assertEqual(BaseSymbol.ROOT, BaseSymbol('(root)'))
        self.assertEqual(BaseSymbol.ROOT, BaseMetaSymbol.ROOT)

    def test_symbol_to_classname_function(self):
        self.assertEqual(Symbol('_cat10').get_classname(), '_Cat10Token')
        self.assertEqual(Symbol('&').get_classname(), '_AmpersandToken')
        self.assertEqual(Symbol('(').get_classname(), '_LeftParenthesisToken')
        self.assertEqual(Symbol(')').get_classname(), '_RightParenthesisToken')

        self.assertEqual(Symbol('(name)').get_classname(), '_NameToken')
        self.assertEqual(Symbol('(name').get_classname(), '_LeftParenthesisNameToken')

        self.assertEqual(Symbol('-').get_classname(), '_HyphenMinusToken')
        self.assertEqual(Symbol('_').get_classname(), '_LowLineToken')
        self.assertEqual(Symbol('-_').get_classname(), '_HyphenMinusLowLineToken')
        self.assertEqual(Symbol('--').get_classname(), '_HyphenMinusHyphenMinusToken')

        self.assertEqual(Symbol('my-api-call').get_classname(), '_MyApiCallToken')
        self.assertEqual(Symbol('call-').get_classname(), '_CallToken')


if __name__ == '__main__':
    unittest.main()
