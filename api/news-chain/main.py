import os
import json
import uuid
import hashlib
import logging
import asyncio

from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ValidationError
from dotenv import load_dotenv
from web3 import Web3
from web3.middleware import geth_poa_middleware

from common.utils.kafka_delivery import BoundedKafkaProducer as AIOKafkaProducer, consumer_size_kwargs, consume_at_least_once

from common.category_catalog import CATEGORY_IDS
from common.utils.blockchain import send_signed_tx, wait_for_receipt_blocking, require_no_pending_transaction, validation_response_from_document, find_contract_event
from common.utils.hash_utils import (
    multihash_to_base58,
    multihash_to_base58_dict,
    hash_text_to_multihash,
    cid_to_multihash_tuple,
    safe_hex,
)
from common.models.async_models import (
    BlockchainRegisteredResponse,
    BlockchainRegistrationFailedResponse,
    RegisterBlockchainPayload,
    RequestValidationPayload,
    ValidationCompletedPayload,
    RequestValidationRequest,
    ValidationCompletedResponse,
    ValidatorConfig,
    ValidatorConfigEvent,
    ValidatorConfigEventPayload,
    ValidatorType,
    ValidationExecutionStatus,
)
from common.utils.kafka_contracts import DEFAULT_KAFKA_BOOTSTRAP, DEFAULT_TOPIC_REQUESTS_BLOCKCHAIN, DEFAULT_TOPIC_RESPONSES, kafka_security_kwargs
from common.utils.ipfs_client import get_ipfs_text, get_ipfs_json
from common.utils.logging_utils import configure_single_line_json_logging
from common.models.protocol_models import (
    AssertionsDocumentV2,
    SourceDocumentStorage,
    ValidationMode,
    build_assertion_validation_payload_v2,
)


from common.utils.kafka_delivery import supervise_consumer, ProcessingKafkaConsumer as AIOKafkaConsumer, publish_terminal_error



# =========================================================
# Config
# =========================================================
load_dotenv()

log_level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
configure_single_line_json_logging(log_level)
logger = logging.getLogger("TrustNewsAPI")

RPC_URL = os.getenv("RPC_URL")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
ACCOUNT_ADDRESS = Web3.to_checksum_address(os.getenv("ACCOUNT_ADDRESS"))
CONTRACT_ADDRESS = os.getenv("CONTRACT_ADDRESS")
CONTRACT_ABI_PATH = os.getenv("CONTRACT_ABI_PATH", "TrustNews.json")

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", DEFAULT_KAFKA_BOOTSTRAP)
KAFKA_REQUEST_TOPIC = os.getenv("KAFKA_REQUEST_TOPIC", DEFAULT_TOPIC_REQUESTS_BLOCKCHAIN)
KAFKA_RESPONSE_TOPIC = os.getenv("KAFKA_RESPONSE_TOPIC", DEFAULT_TOPIC_RESPONSES)

IPFS_FASTAPI_URL = os.getenv("IPFS_FASTAPI_URL", "http://ipfs-fastapi:8060")

# =========================================================
# Web3 / Contract
# =========================================================
w3 = Web3(Web3.HTTPProvider(RPC_URL))
w3.middleware_onion.inject(geth_poa_middleware, layer=0)

try:
    with open(CONTRACT_ABI_PATH) as f:
        artifact = json.load(f)
    abi = artifact["abi"]
    
    # Check if the node is connected
    if not w3.is_connected():
        raise ConnectionError(f"Cannot connect to Web3 RPC: {RPC_URL}")

    contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=abi)
    
    # Check if there is actually bytecode deployed at this address
    if w3.eth.get_code(CONTRACT_ADDRESS) == b'':
        raise ValueError(f"No smart contract code found at {CONTRACT_ADDRESS}. Is the address correct and the chain synced?")

    logger.info(f"✅ Conectado a blockchain - Account: {ACCOUNT_ADDRESS} - Contract: {CONTRACT_ADDRESS}")

except Exception as e:
    logger.critical(f"❌ Error crítico inicializando Web3: {e}")
    raise SystemExit(1) # Kill the app so Docker/K8s knows it failed


# =========================================================
# Helpers
# =========================================================
def ipfs_get_text(cid: str) -> str:
    try:
        return get_ipfs_text(IPFS_FASTAPI_URL, cid)
    except Exception as e:
        logger.exception(f"❌ Error accediendo a IPFS | cid={cid} | {e}")
        return None




def ipfs_get_json(cid: str) -> Optional[dict]:
    try:
        return get_ipfs_json(IPFS_FASTAPI_URL, cid)
    except Exception as e:
        logger.warning(f"No se pudo parsear JSON de IPFS | cid={cid}: {e}")
        return None


def normalize_validator_config(cid: str) -> Optional[ValidatorConfig]:
    data = ipfs_get_json(cid)
    if not data:
        return None
    try:
        return ValidatorConfig(**data)
    except Exception as e:
        logger.warning(f"Config de validador no cumple modelo | cid={cid}: {e}")
        return None


def get_validator_categories(validator_address: str) -> List[Dict[str, Any]]:
    """Return the category ids/names where a validator is registered."""
    categories = []
    try:
        checksum = Web3.to_checksum_address(validator_address)
        for category_id in sorted(CATEGORY_IDS):
            validators = contract.functions.getValidatorsByCategory(category_id).call()
            if any(str(v).lower() == checksum.lower() for v in validators):
                categories.append({
                    "id": category_id,
                    "name": contract.functions.categories(category_id).call()
                })
    except Exception as e:
        logger.warning(f"No se pudieron recuperar categorías del validador {validator_address}: {e}")
    return categories


def load_registration_document(cid: str) -> AssertionsDocumentV2:
    raw_document = ipfs_get_json(cid)
    if not raw_document:
        raise ValueError(f"IPFS document not found or invalid JSON for cid={cid}")
    document = AssertionsDocumentV2(**raw_document)
    if document.mode != ValidationMode.BLOCKCHAIN:
        raise ValueError(
            f"IPFS document mode must be BLOCKCHAIN, received {document.mode.value}"
        )
    return document


def parse_registernew_event(
    receipt,
    data: RegisterBlockchainPayload,
    document: AssertionsDocumentV2,
) -> dict:
    class AttrDict(dict):
        def __getattr__(self, item):
            return self[item]

    if isinstance(receipt, dict):
        receipt = AttrDict(receipt)
    events = contract.events.RegisterNewResult().process_receipt(receipt)
    if not events:
        logger.warning("No se encontró evento RegisterNewResult; devolviendo info mínima.")
        return {
            "postId": None,
            "cid": data.cid,
            "hash_text": "",
            "assertions": [],
            "tx_hash": safe_hex(getattr(receipt, "transactionHash", "0x")),
        }
    event = events[0]
    postId = event['args']['postId']
    validator_addresses_by_asertion = event['args']['validatorAddressesByAsertion']
    asertions_output = []
    for i, a in enumerate(document.assertions):
        mh = hash_text_to_multihash(a.text)
        digest_hex = mh.digest[2:]
        addrs_raw = validator_addresses_by_asertion[i] if i < len(validator_addresses_by_asertion) else []
        addrs = [{"address": str(x)} for x in addrs_raw]
        asertions_output.append({
            "hash_asertion": "0x" + digest_hex,
            "idAssertion": str(a.assertion_id),
            "assertion_index": a.assertion_index,
            "categoryId": a.categoryId,
            "validatorAddresses": addrs
        })
    hash_new = hash_text_to_multihash(document.post.original_text)
    return {
        "postId": str(postId),
        "cid": data.cid,
        "hash_text": hash_new.digest,
        "assertions": asertions_output,
        "tx_hash": safe_hex(getattr(receipt, "transactionHash", "0x")),
    }

# =========================================================
# FastAPI
# =========================================================
app = FastAPI(title="TrustNews Smart Contract API")


@app.post("/registerNew")
def register_new(data: RegisterBlockchainPayload):
    """Lanza la transacción sin esperar al minado, devolviendo tx_hash."""
    try:
        document = load_registration_document(data.cid)
        return submit_registration(data, document)

    except Exception as e:
        logger.exception(f"Error en registerNew: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def submit_registration(
    data: RegisterBlockchainPayload,
    document: AssertionsDocumentV2,
) -> dict:
    require_no_pending_transaction(w3, ACCOUNT_ADDRESS)
    existing = contract.functions.getNewByCid(cid_to_multihash_tuple(data.cid)).call()
    if existing:
        event = find_contract_event(contract.events.RegisterNewResult(), postId=existing)
        return {"tx_hash": safe_hex(event["transactionHash"]), "result": False}
    logger.info(f"registerNew() invoked by {data.publisher} for cid={data.cid}")
    cid_tuple = cid_to_multihash_tuple(data.cid)
    category_ids = tuple(assertion.categoryId for assertion in document.assertions)
    if not category_ids:
        raise ValueError("Assertions document must contain at least one assertion")

    logger.info(
        f"Preparando llamada a registerNew con cid={data.cid} "
        f"y {len(category_ids)} categorías"
    )
    func_call = contract.functions.registerNew(cid_tuple, category_ids)
    tx_hash = send_signed_tx(w3, func_call, ACCOUNT_ADDRESS, PRIVATE_KEY)
    return {"tx_hash": tx_hash, "result": False}

@app.get("/tx/status/{tx_hash}")
def tx_status(tx_hash: str):
    """Consulta si la transacción está minada y devuelve el payload completo si lo está."""
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
        if receipt is None:
            return {"result": False, "status": "pending"}

        if receipt.status == 1:
            # Transacción minada y exitosa
            try:
                events = contract.events.RegisterNewResult().process_receipt(receipt)
                if not events:
                    return {
                        "result": True,
                        "status": "mined",
                        "blockNumber": receipt.blockNumber,
                        "payload": {"message": "Transaction mined but no events found."}
                    }

                event = events[0]
                postId = event['args']['postId']
                validator_addresses_by_asertion = event['args']['validatorAddressesByAsertion']

                # Construimos payload tipo asincrono
                payload = {
                    "postId": str(postId),
                    "validatorAddressesByAsertion": [
                        [str(a) for a in addrs]
                        for addrs in validator_addresses_by_asertion
                    ],
                    "tx_hash": tx_hash
                }

                return {
                    "result": True,
                    "status": "mined",
                    "blockNumber": receipt.blockNumber,
                    "payload": payload
                }

            except Exception as e:
                logger.error(f"Error al parsear evento de {tx_hash}: {e}")
                return {
                    "result": True,
                    "status": "mined",
                    "blockNumber": receipt.blockNumber,
                    "payload": {"message": "Transaction mined but parse failed."}
                }

        else:
            # Transacción fallida
            return {"result": False, "status": "failed", "blockNumber": receipt.blockNumber}

    except Exception as e:
        logger.error(f"Error consultando estado de TX {tx_hash}: {e}")
        return {"result": False, "status": "error"}

@app.get("/tx/{tx_hash}")
def get_transaction(tx_hash: str):
    """
    Consulta una transacción concreta en la blockchain y devuelve su estado,
    bloque, emisor, receptor y gas utilizado.
    Convierte todos los campos binarios a hex para evitar errores UTF-8.
    """
    try:
        tx = w3.eth.get_transaction(tx_hash)
        receipt = w3.eth.get_transaction_receipt(tx_hash)

        if not tx:
            raise HTTPException(status_code=404, detail=f"No existe la transacción {tx_hash}")



        result = {
            "tx_hash": safe_hex(tx.hash),
            "from": tx["from"],
            "to": tx["to"],
            "blockNumber": tx.blockNumber,
            "gas": tx.gas,
            "gasPrice": tx.gasPrice,
            "nonce": tx.nonce,
            "value": tx.value,
        }

        if receipt:
            result.update({
                "status": "success" if receipt.status == 1 else "failed",
                "blockHash": safe_hex(receipt.blockHash),
                "transactionIndex": receipt.transactionIndex,
                "gasUsed": receipt.gasUsed,
                "cumulativeGasUsed": receipt.cumulativeGasUsed,
                "contractAddress": receipt.contractAddress,

            })
        else:
            result["status"] = "pending"

        return {"result": True, "payload": result}

    except Exception as e:
        logger.error(f"Error consultando transacción {tx_hash}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/block/{block_id}")
def get_block(block_id: int):
    """
    Devuelve información del bloque y las transacciones que contiene.
    """
    try:
        block = w3.eth.get_block(block_id, full_transactions=True)
        if not block:
            raise HTTPException(status_code=404, detail=f"No existe el bloque {block_id}")

        block_info = {
            "blockNumber": block.number,
            "blockHash": block.hash.hex(),
            "timestamp": block.timestamp,
            "miner": block.miner,
            "transactionCount": len(block.transactions),
            "transactions": [
                {
                    "tx_hash": tx.hash.hex(),
                    "from": tx["from"],
                    "to": tx["to"],
                    "value": tx["value"],
                    "gas": tx["gas"],
                }
                for tx in block.transactions
            ],
        }

        return {"result": True, "payload": block_info}

    except Exception as e:
        logger.error(f"Error consultando bloque {block_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/blockchain/post/{post_id}")
def get_info_by_postid(post_id: int):
    try:
        # =====================================================
        # 1️⃣ Recuperar los campos planos del Post
        # =====================================================
        document, publisher = contract.functions.getPostFlat(post_id).call()

        logger.info(f"Recuperados datos planos para postId {post_id}: "
                    f"publisher={publisher}, document={document}")

        post_info = {
            "postId": post_id,
            "publisher": publisher,
            "cid": multihash_to_base58(document)
        }
        logger.info(f"Post plano construido para postId {post_id}: {post_info}")

        # =====================================================
        # 2️⃣ Recuperar aserciones y validaciones
        # =====================================================
        asertions_raw = contract.functions.getAsertionsWithValidations(post_id).call()
        logger.info(f"RAW asertionsWithValidations: {asertions_raw}")
        logger.info(f"Recuperadas {len(asertions_raw)} aserciones para postId {post_id}.")
        asertions = []

        for idx_a, a in enumerate(asertions_raw):
            try:
                logger.info(f"Procesando aserción #{idx_a}: {a}")

                # a = (Multihash, ValidationView[], categoryId)
                category_id = a[0]
                raw_validations = a[1]


                logger.info(f"Aserción #{idx_a} tiene {len(raw_validations)} validaciones.")
                validations = []

                for idx_v, v in enumerate(raw_validations):
                    try:
                        logger.info(f"  Validación #{idx_v} cruda: {v}, tipos: {[type(x) for x in v]}")

                        validator_addr = safe_hex(v[0])
                        domain_val = str(v[1])
                        reputation_val = v[2]
                        veredict_val = v[3]
                        cid = v[4]
                        validator_ipfs_config = v[5] if len(v) > 5 else None
                        validator_ipfs_hash = multihash_to_base58(validator_ipfs_config) if validator_ipfs_config else None

                        validation_entry = {
                            "validatorAddress": validator_addr,
                            "domain": domain_val,
                            "reputation": reputation_val,
                            "veredict": veredict_val,
                            "cid": multihash_to_base58(cid),
                            "validator_ipfs_hash": validator_ipfs_hash
                        }
                        validations.append(validation_entry)

                        logger.info(f"  ✅ Validación #{idx_v} procesada correctamente")

                    except Exception as inner_e:
                        logger.exception(f"⚠️ Error procesando validación #{idx_v} de la aserción #{idx_a}: {inner_e}")

                asertions.append({
                    "categoryId": category_id,
                    "validations": validations
                })

            except Exception as inner_a:
                logger.exception(f"⚠️ Error procesando aserción #{idx_a}: {inner_a}")

        post_info["asertions"] = asertions

        logger.info(f"✅ Post {post_id} procesado correctamente.")
        return {"result": True, "post": post_info}

    except Exception as e:
        logger.exception(f"❌ Error al recuperar post {post_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))



@app.get("/blockchain/validators")
def get_validators_with_config(recover_ipfs: bool = Query(True)):
    """Returns validators with their ipfs_hashes and optionally recovers the IPFS config."""
    try:
        addresses, ipfs_configs = contract.functions.getValidatorsWithConfig().call()
        validators = []
        for idx, address in enumerate(addresses):
            cid = multihash_to_base58(ipfs_configs[idx]) if idx < len(ipfs_configs) else None
            config = normalize_validator_config(cid) if recover_ipfs and cid else None
            config_dump = config.model_dump(mode="json") if config else None
            validators.append({
                "validator": safe_hex(address),
                "ipfs_hash": cid,
                "validator_type": (config_dump or {}).get("type", int(ValidatorType.LLM_MEMORY_VALIDATION)),
                "reputation": 1.0,
                "config": config_dump,
                "categories": get_validator_categories(address)
            })
        return {"result": True, "validators": validators}
    except Exception as e:
        logger.exception(f"❌ Error al recuperar validadores: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/blockchain/validators/{validator_address}")
def get_validator_config(validator_address: str, recover_ipfs: bool = Query(True)):
    """Returns one validator with its ipfs_hash and optionally recovers the IPFS config."""
    try:
        checksum = Web3.to_checksum_address(validator_address)
        val_info = contract.functions.validators(checksum).call()
        exists = val_info[2] if len(val_info) > 2 else False
        if not exists:
            raise HTTPException(status_code=404, detail="Validator not found")
        cid = multihash_to_base58(val_info[3]) if len(val_info) > 3 else None
        config = normalize_validator_config(cid) if recover_ipfs and cid else None
        config_dump = config.model_dump(mode="json") if config else None
        return {
            "result": True,
            "validator": {
                "validator": checksum,
                "domain": val_info[0],
                "reputation": 1.0,
                "validator_type": (config_dump or {}).get("type", int(ValidatorType.LLM_MEMORY_VALIDATION)),
                "ipfs_hash": cid,
                "config": config_dump,
                "categories": get_validator_categories(checksum)
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Error al recuperar validador {validator_address}: {e}")
        raise HTTPException(status_code=500, detail=str(e))



# =========================================================
# AGENTE: LISTENER DE EVENTOS BLOCKCHAIN (VALIDATIONS)
# =========================================================

async def blockchain_event_listener():
    producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP, **kafka_security_kwargs())
    await producer.start()

    last_block = w3.eth.block_number
    logger.info(f"⛓️ Listener iniciado | desde bloque {last_block}")

    # Pre-cargamos eventos (más eficiente)
    validation_requested_event = contract.events.ValidationRequested()
    validation_submitted_event = contract.events.ValidationSubmitted()
    new_validator_config_event = contract.events.NewValidatorConfig()

    try:
        while True:
            try:
                latest = w3.eth.block_number

                if latest > last_block:
                    for block in range(last_block + 1, latest + 1):
                        logger.info(f"📦 Procesando bloque {block}")

                        try:
                            block_data = w3.eth.get_block(block, full_transactions=True)
                        except Exception as e:
                            logger.exception(f"❌ Error leyendo bloque {block}: {e}")
                            raise

                        for tx in block_data.transactions:

                            # 🔥 FILTRO 1: solo tx hacia tu contrato
                            if not tx.to or tx.to.lower() != CONTRACT_ADDRESS.lower():
                                continue

                            tx_hash = safe_hex(tx.hash)

                            try:
                                receipt = w3.eth.get_transaction_receipt(tx.hash)
                            except Exception as e:
                                logger.exception(f"❌ Error obteniendo receipt {tx_hash}: {e}")
                                raise

                            # =====================================================
                            # Procesar logs individuales
                            # =====================================================
                            for log in receipt.logs:

                                # 🔥 FILTRO 2: solo logs de tu contrato
                                if log["address"].lower() != CONTRACT_ADDRESS.lower():
                                    continue

                                # =================================================
                                # NewValidatorConfig
                                # =================================================
                                try:
                                    ev = new_validator_config_event.process_log(log)
                                    validator = str(ev["args"]["validator"])
                                    ipfs_hash = multihash_to_base58_dict(ev["args"]["ipfsConfig"])
                                    config = normalize_validator_config(ipfs_hash)
                                    logger.info(f"📨 NewValidatorConfig | validator={validator} ipfs_hash={ipfs_hash} tx={tx_hash}")

                                    msg = ValidatorConfigEvent(
                                        payload=ValidatorConfigEventPayload(
                                            validator=validator,
                                            ipfs_hash=ipfs_hash,
                                            config=config,
                                        )
                                    )
                                    await producer.send_and_wait(
                                        KAFKA_RESPONSE_TOPIC,
                                        msg.model_dump_json(exclude_none=True).encode(),
                                    )
                                    continue
                                except Exception as e:
                                    if "event signature did not match" in str(e):
                                        pass
                                    else:
                                        logger.error(f"❌ Error procesando NewValidatorConfig: {str(e)}")
                                        raise

                                # =================================================
                                # ValidationRequested
                                # =================================================
                                try:
                                    logger.info(f"🔎 Intentando procesar log como ValidationRequested | tx={tx_hash}")
                                    ev = validation_requested_event.process_log(log)
                                    logger.info(f"✅ Log decodificado correctamente como ValidationRequested | tx={tx_hash}")

                                    post_id = str(ev["args"]["postId"])
                                    validator = str(ev["args"]["validator"])
                                    assertion_index = int(ev["args"]["asertionIndex"])+1

                                    logger.info(
                                        f"📨 ValidationRequested | "
                                        f"post={post_id} "
                                        f"assertion={assertion_index} "
                                        f"validator={validator} "
                                        f"tx={tx_hash}"
                                    )

                                    # ------------------------------------------------
                                    # Obtener CID del documento
                                    # ------------------------------------------------
                                    raw_multihash = ev["args"]["postDocument"]
                                    logger.info(f"🔗 Multihash recibido del contrato: {raw_multihash}")

                                    cid_post = multihash_to_base58_dict(raw_multihash)
                                    logger.info(f"🌍 CID convertido a base58: {cid_post}")

                                    # ------------------------------------------------
                                    # Descargar documento desde IPFS
                                    # ------------------------------------------------
                                    logger.info(f"📥 Descargando documento desde IPFS | cid={cid_post}")
                                    post_json = ipfs_get_json(cid_post)

                                    if not post_json:
                                        logger.warning(f"⚠️ Documento IPFS vacío o no encontrado | cid={cid_post}")
                                        continue

                                    logger.info("🧩 Documento JSON recuperado correctamente desde IPFS")
                                    assertions_document = AssertionsDocumentV2(**post_json)
                                    logger.info(f"[news-chain] loaded assertions-document-v2 from IPFS cid={cid_post}")

                                    assertion = next((item for item in assertions_document.assertions if int(item.assertion_index) == int(assertion_index - 1)), None)
                                    if assertion is None:
                                        logger.warning(f"⚠️ Assertion no encontrada en documento | post={post_id} assertion_index={assertion_index - 1}")
                                        continue

                                    payload_v2 = build_assertion_validation_payload_v2(
                                        mode="BLOCKCHAIN",
                                        assertion=assertion,
                                        storage=SourceDocumentStorage.IPFS,
                                        post_id=post_id,
                                        cid=cid_post,
                                        order_id=None,
                                        origin_url=assertions_document.post.source_url,
                                        origin_domain=assertions_document.post.source_domain,
                                    )
                                    logger.info(f"[news-chain] built assertion-validation-payload-v2 assertion_id={assertion.assertion_id}")

                                    msg = RequestValidationRequest(
                                        order_id="",
                                        payload=RequestValidationPayload(
                                            postId=post_id,
                                            idValidator=validator,
                                            idAssertion=str(assertion.assertion_id),
                                            text=assertion.text,
                                            assertion_validation_payload=payload_v2,
                                            source_document_cid=cid_post,
                                        ),
                                    )
                                
                                    logger.info(
                                        f"📦 Mensaje Kafka construido | "
                                        f"topic={KAFKA_RESPONSE_TOPIC} "
                                        f"post={post_id} assertion={assertion_index}"
                                    )
                                    await producer.send_and_wait(
                                        KAFKA_RESPONSE_TOPIC,
                                        msg.model_dump_json().encode(),
                                    )
                                
                                    logger.info(
                                        f"[news-chain] forwarding blockchain event to Kafka post_id={post_id} assertion_index={assertion_index - 1}"
                                    )
                                    continue  # Si se procesó como ValidationRequested, no intentamos ValidationSubmitted

                                except Exception as e:
                                    if "event signature did not match" in str(e):
                                        pass  # No es este evento, continuar
                                    else:
                                        logger.error(f"❌ Error procesando ValidationRequested: {str(e)}")
                                        raise

                                # =================================================
                                # ValidationSubmitted
                                # =================================================
                                try:
                                    ev = validation_submitted_event.process_log(log)

                                    post_id = str(ev["args"]["postId"])
                                    validator = str(ev["args"]["validator"])
                                    assertion_index = int(ev["args"]["asertionIndex"])+1

                                    logger.info(
                                        f"📨 ValidationSubmitted | "
                                        f"post={post_id} "
                                        f"assertion={assertion_index} "
                                        f"validator={validator} "
                                        f"tx={tx_hash}"
                                    )

                                    #cid_post = multihash_to_base58_dict(
                                    #    ev["args"]["postDocument"]
                                    #)
                                    cid_validation = multihash_to_base58_dict(
                                        ev["args"]["validationDocument"]
                                    )

                                    #post_json = json.loads(ipfs_get_text(cid_post))
                                    validation_json = ipfs_get_json(cid_validation)
                                    msg = validation_response_from_document(
                                        validation_json, post_id, assertion_index, validator, tx_hash)

                                    await producer.send_and_wait(
                                        KAFKA_RESPONSE_TOPIC,
                                        msg.model_dump_json().encode(),
                                    )

                                except Exception as e:
                                    if "event signature did not match" not in str(e):
                                        logger.error(f"❌ Error procesando ValidationSubmitted: {str(e)}")
                                        raise

                        last_block = block

            except Exception:
                logger.exception("Blockchain event publication pending; retrying block")
            await asyncio.sleep(2)

    finally:
        await producer.stop()
        logger.info("🛑 Kafka producer detenido")



async def consume_register_kafka():
    """Consume mensajes de Kafka para registrarlos en la Blockchain."""
    logger.info(f"Iniciando consumidor Kafka en {KAFKA_BOOTSTRAP}...")
    
    consumer = AIOKafkaConsumer(
        KAFKA_REQUEST_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id="trustnews-api-group",
        auto_offset_reset="earliest",
        **consumer_size_kwargs(),
        **kafka_security_kwargs(),
    )
    producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP, **kafka_security_kwargs())
    
    try:
        await consumer.start()
        await producer.start()
        logger.info(f"✅ Conectado a Kafka. Escuchando: {KAFKA_REQUEST_TOPIC}")

        async def process(value):
            payload_msg = {}
            start_time = asyncio.get_event_loop().time()
            stage = "PAYLOAD_VALIDATION"
            tx_hash = None
            
            try:
                # 1. Parsear el mensaje JSON
                payload_msg = json.loads(value.decode())
                order_id = payload_msg.get("order_id", str(uuid.uuid4()))
                
                logger.info(f"--- [START {order_id}] Mensaje recibido de Kafka ---")

                # 2. Validar el payload con el modelo Pydantic
                # Extraemos el contenido de 'payload' del mensaje Kafka
                inner_data = payload_msg.get("payload", {})
                publish_input = RegisterBlockchainPayload(**inner_data)

                stage = "IPFS_READ"
                assertions_document = await asyncio.to_thread(
                    load_registration_document,
                    publish_input.cid,
                )
                logger.info(
                    f"[{order_id}] Payload y documento IPFS validados "
                    f"cid={publish_input.cid} assertions={len(assertions_document.assertions)}"
                )

                # 3. Paso 1: Enviar transacción a la Blockchain (Geth)
                stage = "TX_SUBMIT"
                logger.info(f"[{order_id}] ⛓️ Enviando transacción a la red Ethereum...")
                # Ejecutamos en un thread aparte porque web3.py suele ser bloqueante
                tx_info = await asyncio.to_thread(
                    submit_registration,
                    publish_input,
                    assertions_document,
                )
                tx_hash = tx_info["tx_hash"]
                logger.info(f"[{order_id}] 🚀 TX enviada con éxito. Hash: {tx_hash}")

                # 4. Paso 2: Esperar confirmación (Mining)
                stage = "TX_MINING"
                logger.info(f"[{order_id}] ⏳ Esperando a que el minero confirme el bloque...")
                receipt = await asyncio.to_thread(wait_for_receipt_blocking, w3, tx_hash)
                
                if receipt.get('status') == 0:
                    raise RuntimeError("Blockchain transaction reverted with status 0")

                logger.info(f"[{order_id}] ✅ TX minada en el bloque {receipt['blockNumber']}")

                # 5. Paso 3: Parsear eventos de la transacción
                stage = "EVENT_PARSE"
                result = await asyncio.to_thread(
                    parse_registernew_event,
                    receipt,
                    publish_input,
                    assertions_document,
                )
                
                # 6. Crear el modelo de respuesta
                response_model = BlockchainRegisteredResponse(
                    action="blockchain_registered",
                    order_id=order_id,
                    evaluation=payload_msg.get("evaluation", {}),
                    payload=result
                )

                # 7. Paso 4: Publicar resultado en el tópico de respuesta
                logger.info(f"[{order_id}] 📤 Publicando resultado en {KAFKA_RESPONSE_TOPIC}...")
                stage = "RESPONSE_PUBLICATION"
                await producer.send_and_wait(
                    KAFKA_RESPONSE_TOPIC, 
                    response_model.model_dump_json(exclude_none=True).encode("utf-8")
                )
                
                duration = round(asyncio.get_event_loop().time() - start_time, 2)
                logger.info(f"--- [END {order_id}] Ciclo completado en {duration}s ---")

            except ValidationError as ve:
                logger.error(f"[{payload_msg.get('order_id', 'N/A')}] ❌ Error de validación: {ve}")
                failure = BlockchainRegistrationFailedResponse(
                    order_id=payload_msg.get("order_id", ""),
                    evaluation=payload_msg.get("evaluation", {}),
                    payload={
                        "stage": stage,
                        "code": "BLOCKCHAIN_CONTRACT_VALIDATION_FAILED",
                        "message": str(ve),
                        "retryable": False,
                        "tx_hash": safe_hex(tx_hash) if tx_hash else None,
                    },
                )
                await producer.send_and_wait(
                    KAFKA_RESPONSE_TOPIC,
                    failure.model_dump_json(exclude_none=True).encode("utf-8"),
                )
            except Exception as e:
                if stage in {"IPFS_READ", "TX_SUBMIT", "TX_MINING", "EVENT_PARSE", "RESPONSE_PUBLICATION"}:
                    raise
                # logger.exception nos dará el traceback completo en Stern
                logger.exception(f"[{payload_msg.get('order_id', 'N/A')}] 💥 Error inesperado: {e}")
                failure = BlockchainRegistrationFailedResponse(
                    order_id=payload_msg.get("order_id", ""),
                    evaluation=payload_msg.get("evaluation", {}),
                    payload={
                        "stage": stage,
                        "code": "BLOCKCHAIN_REGISTRATION_FAILED",
                        "message": str(e),
                        "retryable": stage in {"IPFS_READ", "TX_SUBMIT", "TX_MINING"},
                        "tx_hash": safe_hex(tx_hash) if tx_hash else None,
                    },
                )
                await producer.send_and_wait(
                    KAFKA_RESPONSE_TOPIC,
                    failure.model_dump_json(exclude_none=True).encode("utf-8"),
                )

        async def terminal(value, error):
            data = json.loads(value)
            cid = data.get("payload", {}).get("cid")
            if cid:
                await asyncio.to_thread(require_no_pending_transaction, w3, ACCOUNT_ADDRESS)
                existing = await asyncio.to_thread(contract.functions.getNewByCid(cid_to_multihash_tuple(cid)).call)
                if existing:
                    raise RuntimeError("BLOCKCHAIN_RESULT_PUBLICATION_PENDING")
            await publish_terminal_error(producer, value, error)

        await consume_at_least_once(consumer, process, name="registration", on_terminal=terminal)

    except Exception as e:
        logger.error(f"Fallo crítico en el loop del consumidor: {e}")
    finally:
        await consumer.stop()
        await producer.stop()
        logger.info("🔌 Conexiones de Kafka cerradas")
        
# =========================================================
# Startup
# =========================================================

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(blockchain_event_listener())
    logger.info("🚀 Agente de eventos blockchain iniciado")
        
    app.state.kafka_consumer_task = asyncio.create_task(supervise_consumer(consume_register_kafka))
    logger.info("Kafka consumer iniciado en background")


@app.on_event("shutdown")
async def shutdown_event():
    task = getattr(app.state, "kafka_consumer_task", None)
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
