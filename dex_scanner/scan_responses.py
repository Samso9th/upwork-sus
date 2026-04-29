class HandlePoolResponse:
    # Ignorable responses for reports
    IGNORABLE = "IGNORABLE"
    NOT_UNIV2 = "NOT_UNIV2"
    NOT_EXACTLY_ONE_SUPPORTED_BASE_TOKEN = "NOT_EXACTLY_ONE_SUPPORTED_BASE_TOKEN"
    NOT_VALID_ERC20 = "NOT_VALID_ERC20"
    ERROR = "ERROR"

    # Layer 1 Filters
    MIN_LIQUIDITY = "MIN_LIQUIDITY"
    MCAP_RANGE = "MCAP_RANGE"
    MIN_CREATION_BLOCKS = "MIN_CREATION_BLOCKS"
    NOT_OPEN_SOURCE = "NOT_OPEN_SOURCE"
    HONEYPOT = "HONEYPOT"
    HIGH_TAX = "HIGH_TAX"
    OWNERSHIP_NOT_RENOUNCED = "OWNERSHIP_NOT_RENOUNCED"
    MINTABLE = "MINTABLE"
    LOW_HOLDER_COUNT = "LOW_HOLDER_COUNT"
    HIGH_NON_LOCKED_LIQ = "HIGH_NON_LOCKED_LIQ"
    TOP_5_HOLDERS_ABOVE_TH = "TOP_5_HOLDERS_ABOVE_TH"
    DEV_WALLET_HIGH_BALANCE = "DEV_WALLET_HIGH_BALANCE"
    MIN_24H_VOLUME = "MIN_24H_VOLUME"
    BOTTED_COIN = "BOTTED_COIN"

    # Layer 2 Filters
    NO_BUY_OUTLIER = "NO_BUY_OUTLIER"

    # PASSED
    PASSED = "PASSED"


IGNORABLE_REPORT_RESPONSES = [
    HandlePoolResponse.IGNORABLE,
    HandlePoolResponse.NOT_UNIV2,
    HandlePoolResponse.NOT_EXACTLY_ONE_SUPPORTED_BASE_TOKEN,
    HandlePoolResponse.NOT_VALID_ERC20,
    HandlePoolResponse.ERROR,
]

DISPLAY_ORDER_FOR_FAIL_RESPONSES_ON_REPORT = [
    HandlePoolResponse.MIN_LIQUIDITY,
    HandlePoolResponse.MCAP_RANGE,
    HandlePoolResponse.MIN_CREATION_BLOCKS,
    HandlePoolResponse.NOT_OPEN_SOURCE,
    HandlePoolResponse.HONEYPOT,
    HandlePoolResponse.HIGH_TAX,
    HandlePoolResponse.OWNERSHIP_NOT_RENOUNCED,
    HandlePoolResponse.MINTABLE,
    HandlePoolResponse.LOW_HOLDER_COUNT,
    HandlePoolResponse.HIGH_NON_LOCKED_LIQ,
    HandlePoolResponse.TOP_5_HOLDERS_ABOVE_TH,
    HandlePoolResponse.DEV_WALLET_HIGH_BALANCE,
    HandlePoolResponse.MIN_24H_VOLUME,
    HandlePoolResponse.NO_BUY_OUTLIER,
    HandlePoolResponse.BOTTED_COIN,
]


FAIL_RESPONSE_TO_DETAIL_TEXT = {
    HandlePoolResponse.NOT_OPEN_SOURCE: "Token code is not open source",
    HandlePoolResponse.HONEYPOT: "Token is possibly a honeypot",
    HandlePoolResponse.HIGH_TAX: "Token tax is too high",
    HandlePoolResponse.OWNERSHIP_NOT_RENOUNCED: "Token ownership has not been renounced",
    HandlePoolResponse.MINTABLE: "Token is mintable",
    HandlePoolResponse.LOW_HOLDER_COUNT: "Token does not have enough holders",
    HandlePoolResponse.HIGH_NON_LOCKED_LIQ: "Token has too much unlocked liquidity",
    HandlePoolResponse.TOP_5_HOLDERS_ABOVE_TH: "Top 5 holders have too much of the total supply",
    HandlePoolResponse.DEV_WALLET_HIGH_BALANCE: "Team owns too much of the total supply",
    HandlePoolResponse.MIN_LIQUIDITY: "Below minimum liquidity",
    HandlePoolResponse.MCAP_RANGE: "Outside market cap range",
    HandlePoolResponse.MIN_CREATION_BLOCKS: "Token has not been live long enough",
    HandlePoolResponse.MIN_24H_VOLUME: "24H volume is too low",
    HandlePoolResponse.NO_BUY_OUTLIER: "Buy transactions did not have a significant outlier",
    HandlePoolResponse.BOTTED_COIN: "Token exhibits botted trading behavior",
}
