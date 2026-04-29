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
HOLDERS_THAT_SOLD = [
    {
        "holder_number": 1,
        "prev_balance": 21065354478.37805,
        "new_balance": 11065354478.37805,
    },
    {
        "holder_number": 3,
        "prev_balance": 11065354478.37805,
        "new_balance": 1065354478.37805,
    },
]


if __name__ == "__main__":
    monitor = AlertedTokensMonitor(CHAIN_CONFIG)
    monitor.tg_bot.send_message(
        monitor.chain_config.TG_SIGNALS_CHANNEL_ID,
        tg_msg_templates.top_holder_balance_change_alert(
            monitor.chain_config.REFERENCE_NAME,
            TOKEN_NAME,
            TOKEN_SYMBOL,
            TOKEN_ADDRESS,
            POOL_ADDRESS,
            HOLDERS_THAT_SOLD,
        ),
    )
