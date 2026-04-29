import eth_abi
import eth_utils
from web3.types import LogReceipt

from dex_scanner.data_types import SwapLog, TransferLog


class Swap:
    @staticmethod
    def get_topic_str() -> str:
        return (
            "0x"
            + eth_utils.keccak(
                text="Swap(address,uint256,uint256,uint256,uint256,address)"
            ).hex()
        )

    @staticmethod
    def decode_log(log: LogReceipt) -> SwapLog:
        (amount_0_in, amount_1_in, amount_0_out, amount_1_out) = eth_abi.decode(
            ["uint256", "uint256", "uint256", "uint256"],
            log["data"],
        )
        return SwapLog(
            amount_0_in=amount_0_in,
            amount_1_in=amount_1_in,
            amount_0_out=amount_0_out,
            amount_1_out=amount_1_out,
            tx_hash="0x" + log["transactionHash"].hex(),
            block=log["blockNumber"],
        )


class Transfer:
    @staticmethod
    def get_topic_str() -> str:
        return "0x" + eth_utils.keccak(text="Transfer(address,address,uint256)").hex()

    @staticmethod
    def decode_log(log: LogReceipt) -> TransferLog:
        return TransferLog(
            from_=eth_abi.decode(["address"], log["topics"][1])[0],
            to=eth_abi.decode(["address"], log["topics"][2])[0],
            value=eth_abi.decode(["uint256"], log["data"])[0],
            tx_hash="0x" + log["transactionHash"].hex(),
            log_index=log["logIndex"],
            block=log["blockNumber"],
        )
