"""Offline stand-in for the LLM, used only to exercise the LLM code paths in tests
(no network). It returns schema-valid JSON so merging/validation logic is covered."""


class MockLLM:
    enabled = True
    model = "mock"
    provider = "mock"

    def __init__(self):
        self.ledger, self.failures = [], 0

    def json_call(self, purpose, system, user, images=None, max_tokens=0):
        self.ledger.append({"provider": "mock", "model": "mock", "purpose": purpose,
                            "input_tokens": len(system + user) // 4 + 800 * len(images or []), "output_tokens": 120, "cached": False})
        if purpose == "interpret_request":
            return {"min_outcomes": None, "unit_values": {}, "shared_caps": [], "creative_match": {},
                    "asks_for_test": True, "notes": ["mock note"]}
        if purpose == "check_clearance":
            return {"meets_requirement": None, "observed": "mock observation", "reference": "00:21"}
        if purpose == "write_plan":
            return {"rationale": "Mock rationale that is long enough to be accepted by the merge step for testing.",
                    "findings": {}, "proposed_test": None,
                    "creative_recommendations": [{"ad_variant_id": None, "element": "headline", "reference": "line",
                                                  "proposed_change": "mock", "reason": "mock", "source_id": "not-a-real-id"}],
                    "peer_note": "Mock peer note."}
        return {"ok": True}
