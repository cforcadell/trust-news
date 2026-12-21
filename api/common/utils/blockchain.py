from typing import Optional, Dict, Any
from web3 import Web3
import logging
logger = logging.getLogger("blockchain")

def send_signed_tx(w3,function_call, account_address,private_key, gas_estimate=3_000_000) -> str:
    """Construye, firma y envía tx; devuelve tx_hash (hex) — no espera minado."""


    sender = Web3.to_checksum_address(account_address)
    
    balance = w3.eth.get_balance(sender)
    logger.info(f"Balance de la cuenta {sender}: {w3.from_wei(balance, 'ether')} ETH")

    nonce = w3.eth.get_transaction_count(account_address, "pending")
    
    tx = function_call.build_transaction({
        "from": account_address,
        "nonce": nonce,
        "gas": gas_estimate,
        "gasPrice": w3.eth.gas_price
    })
    signed = w3.eth.account.sign_transaction(tx, private_key)
    tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)
    tx_hash_hex = tx_hash.hex()
    logger.info(f"Transacción enviada: {tx_hash_hex}")
    return tx_hash_hex

def wait_for_receipt_blocking(w3,tx_hash: str, timeout: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Bloqueante: espera al minado y devuelve diccionario receipt (o None si falla)."""


    try:
        # w3.eth.wait_for_transaction_receipt aceptará timeout si se especifica
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=timeout)
        # convertir atributos del receipt a dict simple
        receipt_dict = {
            "transactionHash": receipt.transactionHash.hex() if hasattr(receipt, "transactionHash") else tx_hash,
            "blockNumber": getattr(receipt, "blockNumber", None),
            "status": getattr(receipt, "status", None),
            # logs no serializables completamente; kept minimal
            "logs": [dict(l) for l in getattr(receipt, "logs", []) if hasattr(receipt, "logs")] 
        }
        logger.info(f"Receipt obtenido: tx={receipt_dict['transactionHash']}, block={receipt_dict['blockNumber']}, status={receipt_dict['status']}")
        return receipt_dict
    except Exception as e:
        logger.error(f"Error esperando receipt de {tx_hash}: {e}")
        return None

def send_and_wait(w3, function_call, account_address, private_key, timeout: Optional[int] = None, gas_estimate=3_000_000):
    tx_hash = send_signed_tx(w3, function_call, account_address, private_key, gas_estimate=gas_estimate)
    receipt = wait_for_receipt_blocking(w3, tx_hash, timeout=timeout)
    return tx_hash, receipt


def receipt_succeeded(receipt: Optional[Dict[str, Any]]) -> bool:
    if not receipt:
        return False
    if isinstance(receipt, dict):
        return receipt.get("status") == 1
    return getattr(receipt, "status", None) == 1


def require_successful_receipt(receipt: Optional[Dict[str, Any]], message: str):
    if not receipt_succeeded(receipt):
        raise RuntimeError(message)
    return receipt


def require_no_pending_transaction(w3, account_address):
    """Wait for an ambiguous prior submission to settle before using a new nonce."""
    if w3.eth.get_transaction_count(account_address, "pending") != w3.eth.get_transaction_count(account_address, "latest"):
        raise RuntimeError("BLOCKCHAIN_CONFIRMATION_PENDING")


def find_contract_event(event, **identity):
    """Recover the native chain event corresponding to a confirmed functional effect."""
    events = event.get_logs(fromBlock=0, toBlock="latest", argument_filters=identity)
    for result in reversed(events):
        if all(result["args"].get(key) == value for key, value in identity.items()):
            return result
    raise RuntimeError("BLOCKCHAIN_RESULT_EVENT_UNAVAILABLE")


def validation_response_from_document(document, post_id, assertion_id, validator, tx_hash=None):
    from common.models.async_models import ValidationCompletedResponse, ValidationExecutionStatus

    return ValidationCompletedResponse(
        order_id=document.get("order_id", ""), evaluation=document.get("evaluation", {}),
        payload={
            "postId": str(post_id), "idValidator": validator, "idAssertion": str(assertion_id),
            "approval": document["estado"], "text": document.get("descripcion", ""),
            "tx_hash": tx_hash, "validator_alias": document.get("validator_alias", ""),
            **{name: document.get(name) for name in (
                "sources", "sources_declared", "evidence_used", "evidence_validation",
                "llm_usage", "resolved_model", "evidence_search_response", "evaluation_capture", "search_policy")},
            "execution_status": ValidationExecutionStatus.COMPLETED,
        },
    )
