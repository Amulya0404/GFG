import json
import uuid
from datetime import datetime
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "mock_db.json"
TICKETS_PATH = Path(__file__).resolve().parent.parent / "data" / "tickets.json"


def _load_db():
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def _load_tickets():
    if TICKETS_PATH.exists():
        with open(TICKETS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return []


def _save_tickets(tickets):
    TICKETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(TICKETS_PATH, "w", encoding="utf-8") as f:
        json.dump(tickets, f, indent=2)


def lookup_order(order_id: str) -> dict:
    """Look up order status by order ID (e.g. ORD-1001)."""
    db = _load_db()
    order = db["orders"].get(order_id.upper().strip())
    if not order:
        return {"found": False, "message": f"No order found for {order_id}."}
    return {"found": True, "order_id": order_id.upper(), **order}


def search_faq(query: str) -> dict:
    """Search FAQ knowledge base for answers to common customer questions."""
    db = _load_db()
    query_lower = query.lower()
    matches = []
    for item in db["faqs"]:
        if any(word in item["q"] for word in query_lower.split() if len(word) > 2):
            matches.append(item)
    if not matches:
        for item in db["faqs"]:
            if any(kw in query_lower for kw in item["q"].split()):
                matches.append(item)
    if not matches:
        return {
            "found": False,
            "message": "No exact FAQ match. A support ticket may be needed.",
            "all_topics": [f["q"] for f in db["faqs"]],
        }
    return {"found": True, "results": matches[:3]}


def get_product_info(product_name: str) -> dict:
    """Get product details, price, and availability."""
    db = _load_db()
    products = db["products"]
    name_lower = product_name.lower()
    for name, info in products.items():
        if name_lower in name.lower() or name.lower() in name_lower:
            return {"found": True, "product": name, **info}
    return {
        "found": False,
        "message": f"Product '{product_name}' not found.",
        "available_products": list(products.keys()),
    }


def create_support_ticket(
    customer_name: str, issue: str, priority: str = "normal"
) -> dict:
    """Create a support ticket for issues that need human follow-up."""
    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    ticket = {
        "id": ticket_id,
        "customer_name": customer_name,
        "issue": issue,
        "priority": priority,
        "status": "open",
        "created_at": datetime.utcnow().isoformat() + "Z",
    }
    tickets = _load_tickets()
    tickets.append(ticket)
    _save_tickets(tickets)
    return {
        "success": True,
        "ticket_id": ticket_id,
        "message": f"Support ticket {ticket_id} created. Our team will respond within 24 hours.",
        "estimated_response": "24 hours",
    }


def analyze_sentiment(text: str) -> dict:
    """Analyze customer sentiment to prioritize response tone and escalation."""
    text_lower = text.lower()
    negative_words = [
        "angry",
        "frustrated",
        "terrible",
        "awful",
        "worst",
        "hate",
        "broken",
        "scam",
        "unacceptable",
        "disappointed",
        "never again",
    ]
    positive_words = [
        "thank",
        "great",
        "love",
        "excellent",
        "happy",
        "wonderful",
        "appreciate",
        "perfect",
        "amazing",
    ]
    neg = sum(1 for w in negative_words if w in text_lower)
    pos = sum(1 for w in positive_words if w in text_lower)
    if neg >= 2 or ("refund" in text_lower and neg >= 1):
        sentiment, score, action = "frustrated", -0.7, "escalate_priority"
    elif neg >= 1:
        sentiment, score, action = "concerned", -0.3, "empathize_and_resolve"
    elif pos >= 1:
        sentiment, score, action = "positive", 0.6, "maintain_engagement"
    else:
        sentiment, score, action = "neutral", 0.0, "standard_support"
    return {
        "sentiment": sentiment,
        "score": score,
        "recommended_action": action,
    }


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_order",
            "description": "Look up order status, tracking, and delivery ETA by order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Order ID like ORD-1001",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_faq",
            "description": "Search FAQ for return policy, shipping, warranty, refunds, etc.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Customer question or topic",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_info",
            "description": "Get product price, stock status, and features.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {
                        "type": "string",
                        "description": "Name or partial name of the product",
                    }
                },
                "required": ["product_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_support_ticket",
            "description": "Create a support ticket when the issue needs human follow-up.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_name": {"type": "string"},
                    "issue": {"type": "string"},
                    "priority": {
                        "type": "string",
                        "enum": ["low", "normal", "high", "urgent"],
                    },
                },
                "required": ["customer_name", "issue"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_sentiment",
            "description": "Analyze customer sentiment to adjust tone and escalation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Customer message text"}
                },
                "required": ["text"],
            },
        },
    },
]

TOOL_MAP = {
    "lookup_order": lookup_order,
    "search_faq": search_faq,
    "get_product_info": get_product_info,
    "create_support_ticket": create_support_ticket,
    "analyze_sentiment": analyze_sentiment,
}
