"""Сводка по журналу ModSecurity (JSON) из stdin."""
import json
import sys
from collections import Counter

DECODER = json.JSONDecoder()


def records(text):
    """Записи в журнале идут подряд, между ними строки-разделители."""
    pos = 0
    while True:
        start = text.find("{", pos)
        if start < 0:
            return
        try:
            obj, end = DECODER.raw_decode(text, start)
        except ValueError:
            pos = start + 1
            continue
        pos = end
        yield obj


def main() -> int:
    rules = Counter()
    messages = {}
    blocked = Counter()
    logged = 0

    for rec in records(sys.stdin.read()):
        transaction = rec.get("transaction", {})
        logged += 1
        request = transaction.get("request", {})
        where = f"{request.get('method', '')} {request.get('uri', '')}"
        code = str(transaction.get("response", {}).get("http_code", ""))
        if transaction.get("is_interrupted") or code == "403":
            blocked[where] += 1
        for item in transaction.get("messages", []):
            rule_id = str(item.get("details", {}).get("ruleId", "?"))
            rules[rule_id] += 1
            messages.setdefault(rule_id, item.get("message", ""))

    if logged == 0:
        print("  новых записей в журнале нет")
        return 0
    print(f"  записей в журнале: {logged}")
    for where, count in blocked.most_common():
        print(f"  заблокировано {count:2d} x {where}")
    for rule_id, count in rules.most_common():
        print(f"  {count:3d} x {rule_id}  {messages[rule_id][:80]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
