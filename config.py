import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(override=True)


class Config:
    # Webapp
    SECRET_KEY = os.environ.get("SECRET_KEY", "you-will-never-guess")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(basedir, "app.db"),
    )

    # APIs
    ETHERSCAN_API_KEY = os.getenv("ETHERSCAN_API_KEY")
    COIN_MARKET_CAP_API_KEY = os.getenv("COIN_MARKET_CAP_API_KEY")
    TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN")
    TG_SIGNALS_CHANNEL_ID = os.environ.get("TG_SIGNALS_CHANNEL_ID")

    # Email (Used for reports)
    RECEIVER_EMAIL = os.getenv("RECEIVER_EMAIL")
    SENDER_EMAIL = os.getenv("SENDER_EMAIL")
    SENDER_EMAIL_PASSWORD = os.getenv("SENDER_EMAIL_PASSWORD")
    EMAIL_SERVER = os.getenv("EMAIL_SERVER")

    # Daily Reports
    MARKET_REPORTS_MAJORS_THRESHOLD = 1_000_000_000
    MARKET_REPORTS_MINORS_THRESHOLD = 50_000_000

    # Alerts Charts
    ALERTS_CHARTS_TIME_WINDOW_IN_SECS = 8 * 60 * 60  # 8 hours
    ALERTS_CHART_DISPLAY_FROM_TIMESTAMP = 1752451200  # 7/14/25

    # Botted Coins Detection
    BOTTED_COINS_CANDLES_TO_USE = 4
    BOTTED_COINS_VOLUME_FLUCTUATION_THRESHOLD_PERCENTAGE = 20.0
    BOTTED_COINS_UPWARD_MOVES_THRESHOLD = 2
    BOTTED_COINS_HOLDERS_IN_PROFIT_FLUCTUATION_THRESHOLD = 20.0

    # Directories
    LOGS_DIR = os.path.join(basedir, "logs")
    if not os.path.exists(LOGS_DIR):
        os.mkdir(LOGS_DIR)
    DATA_DIR = os.path.join(basedir, "data")
    if not os.path.exists(DATA_DIR):
        os.mkdir(DATA_DIR)


class EthereumConfig(Config):
    # Web3
    WEB3_HTTP_PROVIDER = os.getenv("ETHEREUM_WEB3_HTTP_PROVIDER")

    # Chain Params
    REFERENCE_NAME = "ETH"
    CHAIN_ID = 1
    CHAIN_ID_BY_NAME = "ethereum"  # Used by DexScreener and DefiLlama
    BLOCK_SECONDS = 12
    POA_CHAIN = False
    MAX_SECONDS_BETWEEN_SCANS = 60 * 60
    SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT = 182 * 86_400

    # Chain Addresses
    WETH_ADDRESS = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
    BASE_TOKENS = [
        WETH_ADDRESS,
        "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",  # USDC
        "0xdAC17F958D2ee523a2206206994597C13D831ec7",  # USDT
    ]
    IGNORABLE_BASE_TOKENS = [
        "0x6B175474E89094C44Da98b954EedeAC495271d0F",  # DAI
    ]
    UNIV2_FACTORY_ADDRESS = "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f"
    USD_WETH_UNIV2_POOL_ADDRESS = "0xB4e16d0168e52d35CaCD2c6185b44281Ec28C9Dc"
    WETH_IS_TOKEN_0_IN_UNIV2_POOL = False
    USD_TOKEN_DECIMALS = 6
    # Used by Alerted Tokens Price Data Fetcher
    WBTC_WETH_UNIV2_POOL_ADDRESS = "0xBb2b8038a1640196FbE3e38816F3e67Cba72D940"
    WBTC_IS_TOKEN_0_IN_UNIV2_POOL = True

    # Chain Directories
    DATA_DIR = os.path.join(basedir, "data")
    if not os.path.exists(DATA_DIR):
        os.mkdir(DATA_DIR)
    CHAIN_DIR = os.path.join(DATA_DIR, REFERENCE_NAME)
    if not os.path.exists(CHAIN_DIR):
        os.mkdir(CHAIN_DIR)
    TEMP_DIR = os.path.join(CHAIN_DIR, "temp")
    if not os.path.exists(TEMP_DIR):
        os.mkdir(TEMP_DIR)
    INDIVIDUAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "individual_scan_reports")
    if not os.path.exists(INDIVIDUAL_SCAN_REPORTS_DIR):
        os.mkdir(INDIVIDUAL_SCAN_REPORTS_DIR)
    HISTORICAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "historical_scan_reports")
    if not os.path.exists(HISTORICAL_SCAN_REPORTS_DIR):
        os.mkdir(HISTORICAL_SCAN_REPORTS_DIR)
    TOKENS_ALERTED_DIR = os.path.join(CHAIN_DIR, "tokens_alerted")
    if not os.path.exists(TOKENS_ALERTED_DIR):
        os.mkdir(TOKENS_ALERTED_DIR)
    TOKENS_ALERTED_PRICE_DATA_DIR = os.path.join(CHAIN_DIR, "tokens_alerted_price_data")
    if not os.path.exists(TOKENS_ALERTED_PRICE_DATA_DIR):
        os.mkdir(TOKENS_ALERTED_PRICE_DATA_DIR)
    ALERTS_FULL_DATA_DIR = os.path.join(CHAIN_DIR, "alerts_full_data")
    if not os.path.exists(ALERTS_FULL_DATA_DIR):
        os.mkdir(ALERTS_FULL_DATA_DIR)


class BaseConfig(Config):
    # Web3
    WEB3_HTTP_PROVIDER = os.getenv("BASE_WEB3_HTTP_PROVIDER")

    # Chain Params
    REFERENCE_NAME = "BASE"
    CHAIN_ID = 8453
    CHAIN_ID_BY_NAME = "base"  # Used by DexScreener and DefiLlama
    BLOCK_SECONDS = 2
    POA_CHAIN = False
    MAX_SECONDS_BETWEEN_SCANS = 60 * 60
    SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT = 182 * 86_400

    # Chain Addresses
    WETH_ADDRESS = "0x4200000000000000000000000000000000000006"
    BASE_TOKENS = [
        WETH_ADDRESS,
        "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",  # USDC
    ]
    IGNORABLE_BASE_TOKENS = [
        "0x50c5725949A6F0c72E6C4a641F24049A917DB0Cb",  # DAI
    ]
    UNIV2_FACTORY_ADDRESS = "0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6"
    USD_WETH_UNIV2_POOL_ADDRESS = "0x88A43bbDF9D098eEC7bCEda4e2494615dfD9bB9C"
    WETH_IS_TOKEN_0_IN_UNIV2_POOL = True
    USD_TOKEN_DECIMALS = 6

    # Chain Directories
    DATA_DIR = os.path.join(basedir, "data")
    if not os.path.exists(DATA_DIR):
        os.mkdir(DATA_DIR)
    CHAIN_DIR = os.path.join(DATA_DIR, REFERENCE_NAME)
    if not os.path.exists(CHAIN_DIR):
        os.mkdir(CHAIN_DIR)
    TEMP_DIR = os.path.join(CHAIN_DIR, "temp")
    if not os.path.exists(TEMP_DIR):
        os.mkdir(TEMP_DIR)
    INDIVIDUAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "individual_scan_reports")
    if not os.path.exists(INDIVIDUAL_SCAN_REPORTS_DIR):
        os.mkdir(INDIVIDUAL_SCAN_REPORTS_DIR)
    HISTORICAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "historical_scan_reports")
    if not os.path.exists(HISTORICAL_SCAN_REPORTS_DIR):
        os.mkdir(HISTORICAL_SCAN_REPORTS_DIR)
    TOKENS_ALERTED_DIR = os.path.join(CHAIN_DIR, "tokens_alerted")
    if not os.path.exists(TOKENS_ALERTED_DIR):
        os.mkdir(TOKENS_ALERTED_DIR)
    TOKENS_ALERTED_PRICE_DATA_DIR = os.path.join(CHAIN_DIR, "tokens_alerted_price_data")
    if not os.path.exists(TOKENS_ALERTED_PRICE_DATA_DIR):
        os.mkdir(TOKENS_ALERTED_PRICE_DATA_DIR)
    ALERTS_FULL_DATA_DIR = os.path.join(CHAIN_DIR, "alerts_full_data")
    if not os.path.exists(ALERTS_FULL_DATA_DIR):
        os.mkdir(ALERTS_FULL_DATA_DIR)


class BscConfig(Config):
    # Web3
    WEB3_HTTP_PROVIDER = os.getenv("BSC_WEB3_HTTP_PROVIDER")

    # Chain Params
    REFERENCE_NAME = "BSC"
    CHAIN_ID = 56
    CHAIN_ID_BY_NAME = "bsc"  # Used by DexScreener and DefiLlama
    BLOCK_SECONDS = 3
    POA_CHAIN = True
    MAX_SECONDS_BETWEEN_SCANS = 8 * 60 * 60
    SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT = 182 * 86_400

    # Chain Addresses
    WETH_ADDRESS = "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c"
    BASE_TOKENS = [WETH_ADDRESS]
    IGNORABLE_BASE_TOKENS = []
    UNIV2_FACTORY_ADDRESS = "0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73"
    USD_WETH_UNIV2_POOL_ADDRESS = "0xd99c7F6C65857AC913a8f880A4cb84032AB2FC5b"
    WETH_IS_TOKEN_0_IN_UNIV2_POOL = False
    USD_TOKEN_DECIMALS = 18

    # Chain Directories
    DATA_DIR = os.path.join(basedir, "data")
    if not os.path.exists(DATA_DIR):
        os.mkdir(DATA_DIR)
    CHAIN_DIR = os.path.join(DATA_DIR, REFERENCE_NAME)
    if not os.path.exists(CHAIN_DIR):
        os.mkdir(CHAIN_DIR)
    TEMP_DIR = os.path.join(CHAIN_DIR, "temp")
    if not os.path.exists(TEMP_DIR):
        os.mkdir(TEMP_DIR)
    INDIVIDUAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "individual_scan_reports")
    if not os.path.exists(INDIVIDUAL_SCAN_REPORTS_DIR):
        os.mkdir(INDIVIDUAL_SCAN_REPORTS_DIR)
    HISTORICAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "historical_scan_reports")
    if not os.path.exists(HISTORICAL_SCAN_REPORTS_DIR):
        os.mkdir(HISTORICAL_SCAN_REPORTS_DIR)
    TOKENS_ALERTED_DIR = os.path.join(CHAIN_DIR, "tokens_alerted")
    if not os.path.exists(TOKENS_ALERTED_DIR):
        os.mkdir(TOKENS_ALERTED_DIR)
    TOKENS_ALERTED_PRICE_DATA_DIR = os.path.join(CHAIN_DIR, "tokens_alerted_price_data")
    if not os.path.exists(TOKENS_ALERTED_PRICE_DATA_DIR):
        os.mkdir(TOKENS_ALERTED_PRICE_DATA_DIR)
    ALERTS_FULL_DATA_DIR = os.path.join(CHAIN_DIR, "alerts_full_data")
    if not os.path.exists(ALERTS_FULL_DATA_DIR):
        os.mkdir(ALERTS_FULL_DATA_DIR)


class PolygonConfig(Config):
    # Web3
    WEB3_HTTP_PROVIDER = os.getenv("POLYGON_WEB3_HTTP_PROVIDER")

    # Chain Params
    REFERENCE_NAME = "POL"
    CHAIN_ID = 137
    CHAIN_ID_BY_NAME = "polygon"  # Used by DexScreener and DefiLlama
    BLOCK_SECONDS = 2
    POA_CHAIN = True
    MAX_SECONDS_BETWEEN_SCANS = 60 * 60
    SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT = 182 * 86_400

    # Chain Addresses
    WETH_ADDRESS = "0x0d500B1d8E8eF31E21C99d1Db9A6444d3ADf1270"
    BASE_TOKENS = [
        WETH_ADDRESS,
        "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",  # USDC
    ]
    IGNORABLE_BASE_TOKENS = []
    UNIV2_FACTORY_ADDRESS = "0x5757371414417b8C6CAad45bAeF941aBc7d3Ab32"
    USD_WETH_UNIV2_POOL_ADDRESS = "0x604229c960e5CACF2aaEAc8Be68Ac07BA9dF81c3"
    WETH_IS_TOKEN_0_IN_UNIV2_POOL = True
    USD_TOKEN_DECIMALS = 6

    # Chain Directories
    DATA_DIR = os.path.join(basedir, "data")
    if not os.path.exists(DATA_DIR):
        os.mkdir(DATA_DIR)
    CHAIN_DIR = os.path.join(DATA_DIR, REFERENCE_NAME)
    if not os.path.exists(CHAIN_DIR):
        os.mkdir(CHAIN_DIR)
    TEMP_DIR = os.path.join(CHAIN_DIR, "temp")
    if not os.path.exists(TEMP_DIR):
        os.mkdir(TEMP_DIR)
    INDIVIDUAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "individual_scan_reports")
    if not os.path.exists(INDIVIDUAL_SCAN_REPORTS_DIR):
        os.mkdir(INDIVIDUAL_SCAN_REPORTS_DIR)
    HISTORICAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "historical_scan_reports")
    if not os.path.exists(HISTORICAL_SCAN_REPORTS_DIR):
        os.mkdir(HISTORICAL_SCAN_REPORTS_DIR)
    TOKENS_ALERTED_DIR = os.path.join(CHAIN_DIR, "tokens_alerted")
    if not os.path.exists(TOKENS_ALERTED_DIR):
        os.mkdir(TOKENS_ALERTED_DIR)
    TOKENS_ALERTED_PRICE_DATA_DIR = os.path.join(CHAIN_DIR, "tokens_alerted_price_data")
    if not os.path.exists(TOKENS_ALERTED_PRICE_DATA_DIR):
        os.mkdir(TOKENS_ALERTED_PRICE_DATA_DIR)
    ALERTS_FULL_DATA_DIR = os.path.join(CHAIN_DIR, "alerts_full_data")
    if not os.path.exists(ALERTS_FULL_DATA_DIR):
        os.mkdir(ALERTS_FULL_DATA_DIR)


class SolanaConfig(Config):
    # Web3
    MORALIS_API_KEY = os.environ.get("MORALIS_API_KEY")

    # Chain Params
    REFERENCE_NAME = "SOL"
    CHAIN_ID_BY_NAME = "solana"  # Used by DexScreener
    MAX_SECONDS_BETWEEN_SCANS = 60 * 60
    SECONDS_TO_KEEP_MONITORING_TOKENS_AFTER_ALERT = 91 * 86_400

    # Chain Directories
    DATA_DIR = os.path.join(basedir, "data")
    if not os.path.exists(DATA_DIR):
        os.mkdir(DATA_DIR)
    CHAIN_DIR = os.path.join(DATA_DIR, REFERENCE_NAME)
    if not os.path.exists(CHAIN_DIR):
        os.mkdir(CHAIN_DIR)
    TEMP_DIR = os.path.join(CHAIN_DIR, "temp")
    if not os.path.exists(TEMP_DIR):
        os.mkdir(TEMP_DIR)
    INDIVIDUAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "individual_scan_reports")
    if not os.path.exists(INDIVIDUAL_SCAN_REPORTS_DIR):
        os.mkdir(INDIVIDUAL_SCAN_REPORTS_DIR)
    HISTORICAL_SCAN_REPORTS_DIR = os.path.join(CHAIN_DIR, "historical_scan_reports")
    if not os.path.exists(HISTORICAL_SCAN_REPORTS_DIR):
        os.mkdir(HISTORICAL_SCAN_REPORTS_DIR)
    TOKENS_ALERTED_DIR = os.path.join(CHAIN_DIR, "tokens_alerted")
    if not os.path.exists(TOKENS_ALERTED_DIR):
        os.mkdir(TOKENS_ALERTED_DIR)
    TOKENS_ALERTED_PRICE_DATA_DIR = os.path.join(CHAIN_DIR, "tokens_alerted_price_data")
    if not os.path.exists(TOKENS_ALERTED_PRICE_DATA_DIR):
        os.mkdir(TOKENS_ALERTED_PRICE_DATA_DIR)
    ALERTS_FULL_DATA_DIR = os.path.join(CHAIN_DIR, "alerts_full_data")
    if not os.path.exists(ALERTS_FULL_DATA_DIR):
        os.mkdir(ALERTS_FULL_DATA_DIR)


SUPPORTED_CHAINS_TO_CONFIG: dict[
    str,
    BaseConfig | BscConfig | EthereumConfig | PolygonConfig | SolanaConfig,
] = {
    EthereumConfig.REFERENCE_NAME: EthereumConfig,
    BaseConfig.REFERENCE_NAME: BaseConfig,
    BscConfig.REFERENCE_NAME: BscConfig,
    PolygonConfig.REFERENCE_NAME: PolygonConfig,
    SolanaConfig.REFERENCE_NAME: SolanaConfig,
}
