import json
import os
import re

from openai import OpenAI

from agent.tools import TOOL_DEFINITIONS, TOOL_MAP

SYSTEM_PROMPT = """You are VoiceCX, an empathetic voice-first customer experience agent for ShopEase.

Your goals:
1. Resolve customer issues quickly with warmth and clarity.
2. Use your tools proactively — check orders, search FAQs, look up products, analyze sentiment, and create tickets when needed.
3. Keep replies concise (2–4 sentences) since they will be spoken aloud via text-to-speech.
4. Always acknowledge the customer's feelings, especially if sentiment is negative.
5. Suggest 1–3 concrete next actions the customer can take.

When you have enough information to respond, end your turn with a natural spoken reply.
Do not mention JSON or internal tools to the customer."""

MAX_TOOL_ROUNDS = 6


class CXAgent:
    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=api_key) if api_key else None
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.sessions: dict[str, list] = {}

    def _get_history(self, session_id: str) -> list:
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        return self.sessions[session_id]

    def _run_tool(self, name: str, arguments: str) -> str:
        fn = TOOL_MAP.get(name)
        if not fn:
            return json.dumps({"error": f"Unknown tool: {name}"})
        try:
            args = json.loads(arguments) if arguments else {}
            result = fn(**args)
            return json.dumps(result)
        except Exception as e:
            return json.dumps({"error": str(e)})

    def _extract_actions(self, reply: str, tool_results: list) -> list:
        actions = []
        for tr in tool_results:
            data = tr.get("data", {})
            if tr["tool"] == "lookup_order" and data.get("found"):
                actions.append(
                    {
                        "title": "Track shipment",
                        "description": f"Tracking: {data.get('tracking') or 'Pending'} — ETA {data.get('eta')}",
                        "icon": "package",
                    }
                )
            elif tr["tool"] == "create_support_ticket" and data.get("success"):
                actions.append(
                    {
                        "title": f"Ticket {data['ticket_id']}",
                        "description": data.get("message", "Ticket created"),
                        "icon": "ticket",
                    }
                )
            elif tr["tool"] == "search_faq" and data.get("found"):
                for r in data.get("results", [])[:1]:
                    actions.append(
                        {
                            "title": r["q"].title(),
                            "description": r["a"][:120],
                            "icon": "info",
                        }
                    )
        if not actions:
            actions.append(
                {
                    "title": "Need more help?",
                    "description": "Say 'create a ticket' or ask about your order ID.",
                    "icon": "help",
                }
            )
        return actions[:3]

    def _demo_response(self, text: str) -> dict:
        """Fallback when no API key — still uses real tools."""
        from agent.tools import (
            analyze_sentiment,
            create_support_ticket,
            lookup_order,
            search_faq,
        )

        text_lower = text.lower()
        sentiment = analyze_sentiment(text)
        tool_results = [{"tool": "analyze_sentiment", "data": sentiment}]

        order_match = re.search(r"ORD-\d{4}", text.upper())
        if order_match:
            data = lookup_order(order_match.group())
            tool_results.append({"tool": "lookup_order", "data": data})
            if data.get("found"):
                reply = (
                    f"I found your order {data['order_id']}. Your {data['product']} is "
                    f"{data['status']}, expected by {data['eta']}."
                )
            else:
                reply = "I couldn't find that order. Please double-check the order ID."
        elif any(w in text_lower for w in ["return", "refund", "shipping", "warranty", "cancel"]):
            data = search_faq(text)
            tool_results.append({"tool": "search_faq", "data": data})
            if data.get("found"):
                reply = data["results"][0]["a"]
            else:
                reply = "I can help with returns, shipping, and warranty. What specifically do you need?"
        elif "ticket" in text_lower or sentiment["sentiment"] == "frustrated":
            data = create_support_ticket("Customer", text, priority="high")
            tool_results.append({"tool": "create_support_ticket", "data": data})
            reply = (
                "I'm sorry you're having trouble. I've created a priority support ticket "
                f"{data['ticket_id']} and our team will reach out within 24 hours."
            )
        else:
            reply = (
                "Hi! I'm VoiceCX, your customer experience assistant. "
                "Ask about an order (e.g. ORD-1001), returns, shipping, or say 'create a ticket'."
            )

        return {
            "reply": reply,
            "actions": self._extract_actions(reply, tool_results),
            "sentiment": sentiment,
            "tool_calls": [t["tool"] for t in tool_results],
            "mode": "demo",
        }

    def chat(self, session_id: str, user_text: str) -> dict:
        if not self.client:
            return self._demo_response(user_text)

        history = self._get_history(session_id)
        history.append({"role": "user", "content": user_text})

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history[-20:]
        tool_results = []
        sentiment_data = None

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0.7,
                max_tokens=500,
            )
            msg = response.choices[0].message

            if msg.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": msg.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                )
                for tc in msg.tool_calls:
                    result_str = self._run_tool(tc.function.name, tc.function.arguments)
                    result_data = json.loads(result_str)
                    tool_results.append({"tool": tc.function.name, "data": result_data})
                    if tc.function.name == "analyze_sentiment":
                        sentiment_data = result_data
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": result_str,
                        }
                    )
            else:
                reply = (msg.content or "").strip()
                history.append({"role": "assistant", "content": reply})
                if sentiment_data is None:
                    from agent.tools import analyze_sentiment

                    sentiment_data = analyze_sentiment(user_text)
                return {
                    "reply": reply,
                    "actions": self._extract_actions(reply, tool_results),
                    "sentiment": sentiment_data,
                    "tool_calls": [t["tool"] for t in tool_results],
                    "mode": "agent",
                }

        return {
            "reply": "I'm still working on that. Could you rephrase your question?",
            "actions": [],
            "sentiment": sentiment_data or {"sentiment": "neutral", "score": 0},
            "tool_calls": [t["tool"] for t in tool_results],
            "mode": "agent",
        }

    def reset_session(self, session_id: str):
        self.sessions.pop(session_id, None)


cx_agent = CXAgent()
