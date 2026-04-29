from dex_scanner import AlertedTokensMonitor, tg_msg_templates

from config import BaseConfig, BscConfig, EthereumConfig, PolygonConfig

CHAIN_CONFIG = BaseConfig
CHAIN_CONFIG = BscConfig
CHAIN_CONFIG = EthereumConfig
CHAIN_CONFIG = PolygonConfig
TOKEN_NAME = "BITCOIN"
TOKEN_SYMBOL = "BTC"
TOKEN_ADDRESS = "0x6982508145454Ce325dDbE47a25d4ec3d2311933"
POOL_ADDRESS = "0xA43fe16908251ee70EF74718545e4FE6C5cCEc9f"
PRICE_UP = True


if __name__ == "__main__":
    monitor = AlertedTokensMonitor(CHAIN_CONFIG)
    monitor.tg_bot.send_message(
        monitor.chain_config.TG_SIGNALS_CHANNEL_ID,
        tg_msg_templates.volume_spike_alert(
            monitor.chain_config.REFERENCE_NAME,
            TOKEN_NAME,
            TOKEN_SYMBOL,
            TOKEN_ADDRESS,
            POOL_ADDRESS,
            PRICE_UP,
        ),
    )
