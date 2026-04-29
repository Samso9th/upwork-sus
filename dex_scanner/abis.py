import os

import utils


_ABI_DIR = os.path.join(os.path.abspath(os.path.dirname(__file__)), "abis")
ERC20_ABI = utils.load_json(os.path.join(_ABI_DIR, "ERC20.json"))
UNIV2_PAIR_ABI = utils.load_json(os.path.join(_ABI_DIR, "UniswapV2Pair.json"))
