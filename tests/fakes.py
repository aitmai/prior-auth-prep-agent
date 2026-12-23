"""In-memory stand-in for db.connection.query, enough for pipeline and route tests."""
from __future__ import annotations

import copy


class FakeStore:
    def __init__(self):
        self.cases = {}
        self.policies = []
        self.extracted_fields = []
        self.policy_check_results = []
        self.drafts = []
        self.events = []
        self.denials = []

    def add_case(self, **fields):
        case = {
            "id": fields["id"],
            "patient_name": fields.get("patient_name", "Test Patient"),
            "patient_age": fields.get("patient_age", 40),
            "service_description": fields.get("service_description", "MRI lumbar spine"),
            "procedure_code": fields.get("procedure_code", "72148"),
            "diagnosis_code": fields.get("diagnosis_code", "M54.16"),
            "service_category": fields.get("service_category", "imaging_mri"),
            "chart_note_text": fields.get("chart_note_text", "chart note"),
            "payer_name": fields.get("payer_name", "Aetna PPO"),
            "appointment_date": fields.get("appointment_date"),
            "urgency_tier": fields.get("urgency_tier", "routine"),
            "status": fields.get("status", "pending"),
        }
        self.cases[case["id"]] = case
        return case

    def query(self, sql, params=None, fetch=True):
        params = params or ()
        normalized = " ".join(sql.split()).lower()

        if normalized.startswith("select * from cases where id"):
            case = self.cases.get(params[0])
            return [copy.deepcopy(case)] if case else []

        if "from policies where payer_name" in normalized:
            payer, category = params
            return [
                copy.deepcopy(policy)
                for policy in self.policies
                if policy["payer_name"] == payer and policy["service_category"] == category
            ]

        if normalized.startswith("update cases set status"):
            case_id = params[-1]
            if "status = %s" in normalized:
                status = params[0]
            else:
                # Routes such as approve hard-code the target status in SQL.
                status = normalized.split("status = '", 1)[1].split("'", 1)[0]
            if case_id in self.cases:
                self.cases[case_id]["status"] = status
            return None

        if normalized.startswith("insert into extracted_fields"):
            self.extracted_fields.append(
                {
                    "case_id": params[0],
                    "field_name": params[1],
                    "field_value": params[2],
                    "source_note": params[3],
                }
            )
            return None

        if normalized.startswith("insert into policy_check_results"):
            self.policy_check_results.append(
                {
                    "case_id": params[0],
                    "policy_id": params[1],
                    "passed": params[2],
                    "notes": params[3],
                }
            )
            return None

        if normalized.startswith("insert into drafts"):
            if "edited_by" in normalized:
                self.drafts.append(
                    {
                        "case_id": params[0],
                        "version": params[1],
                        "draft_text": params[2],
                        "edited_by": params[3],
                    }
                )
            else:
                self.drafts.append(
                    {"case_id": params[0], "version": 1, "draft_text": params[1]}
                )
            return None

        if normalized.startswith("insert into case_events"):
            self.events.append({"sql": normalized, "params": params})
            return None

        if "from drafts where case_id" in normalized:
            drafts = [d for d in self.drafts if d["case_id"] == params[0]]
            drafts.sort(key=lambda d: d["version"], reverse=True)
            if "select version" in normalized:
                return [{"version": drafts[0]["version"]}] if drafts else []
            return [copy.deepcopy(drafts[0])] if drafts else []

        if "from policy_check_results" in normalized:
            rows = []
            for row in self.policy_check_results:
                if row["case_id"] != params[0]:
                    continue
                enriched = copy.deepcopy(row)
                policy = next((p for p in self.policies if p["id"] == row["policy_id"]), None)
                if policy:
                    enriched["rule_name"] = policy["rule_name"]
                    enriched["rule_description"] = policy["rule_description"]
                rows.append(enriched)
            return rows

        if "from extracted_fields" in normalized:
            return [
                copy.deepcopy(row)
                for row in self.extracted_fields
                if row["case_id"] == params[0]
            ]

        if "from denials" in normalized:
            return []

        if normalized.startswith("select id, patient_name"):
            return list(self.cases.values())

        if "from metrics_snapshot" in normalized:
            return []

        raise AssertionError(f"FakeStore does not handle SQL: {sql}")
