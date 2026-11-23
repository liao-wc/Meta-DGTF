# -*- coding: utf-8 -*-
"""初衷保真门禁：trace 不变量 + IntentBench（主集 + holdout）+ 主张账本存在。

用法：
  python scripts/fidelity_gate.py
  python scripts/fidelity_gate.py --json docs/fidelity_gate_latest.json
退出码：0 = 全绿；1 = 任一硬失败。
"""
from __future__ import annotations
import argparse, json, subprocess, sys, time
from pathlib import Path

# ★ Windows 控制台默认 GBK：检查输出含不可编码字符时 print 会抛 UnicodeEncodeError，
#   而证据落盘在 print 之后 —— 会让「门禁跑了但没证据」。这里统一按 UTF-8 输出。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def _run(args):
    p = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    return {"cmd": " ".join(args), "rc": p.returncode,
            "stdout_tail": (p.stdout or "")[-2000:],
            "stderr_tail": (p.stderr or "")[-1000:]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--latest", type=int, default=20)
    args = ap.parse_args()
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    out = {"schema": "dgtf.fidelity_gate.v1", "ts": ts, "checks": []}
    out["checks"].append({"name": "trace_invariants",
                          "result": _run([PY, "scripts/dgtf_trace_check.py",
                                          "--latest", str(args.latest),
                                          "--completed-only", "--strict"])})
    out["checks"].append({"name": "intent_fidelity",
                          "result": _run([PY, "scripts/run_intent_fidelity.py",
                                          "--strict"])})
    out["checks"].append({"name": "intent_holdout",
                          "result": _run([PY, "scripts/run_intent_fidelity.py",
                                          "--cases",
                                          "artifacts/benchmarks/intent_fidelity_v1/cases_holdout.json",
                                          "--strict"])})
    out["checks"].append({"name": "claims_audit",
                          "result": _run([PY, "scripts/claims_audit.py",
                                          "--json",
                                          "docs/claims_audit_latest.json"])})
    out["checks"].append({"name": "i6_quarantine",
                          "result": _run([PY, "scripts/i6_quarantine.py",
                                          "--check"])})
    out["checks"].append({"name": "ontology_contract",
                          "result": _run([PY, "scripts/test_ontology.py"])})
    out["checks"].append({"name": "dao_audit",
                          "result": _run([PY, "scripts/dao_audit.py",
                                          "--latest", "10", "--check"])})
    out["checks"].append({"name": "research_agenda",
                          "result": _run([PY, "scripts/research_agenda_check.py"])})
    out["checks"].append({"name": "traversal_plan",
                          "result": _run([PY, "scripts/test_traversal_plan.py"])})
    out["checks"].append({"name": "fullchain_audit",
                          "result": _run([PY, "scripts/test_fullchain_audit.py"])})
    out["checks"].append({"name": "state_selector",
                          "result": _run([PY, "scripts/test_state_selector.py"])})
    out["checks"].append({"name": "dao_feedback",
                          "result": _run([PY, "scripts/test_dao_feedback.py"])})
    out["checks"].append({"name": "dao_eml_ab",
                          "result": _run([PY, "scripts/test_dao_eml_ab.py"])})
    out["checks"].append({"name": "state_route_ab",
                          "result": _run([PY, "scripts/test_state_route_ab.py"])})
    out["checks"].append({"name": "layer_state_machine",
                          "result": _run([PY, "scripts/test_layer_state_machine.py"])})
    out["checks"].append({"name": "layer_scheduler_policy",
                          "result": _run([PY, "scripts/test_layer_state_machine_policy.py"])})
    out["checks"].append({"name": "layer_scheduler_replay",
                          "result": _run([PY, "scripts/test_layer_scheduler_replay.py"])})
    out["checks"].append({"name": "layer_scheduler_real",
                          "result": _run([PY, "scripts/test_layer_scheduler_real.py"])})
    out["checks"].append({"name": "layer_scheduler_enforce_loss",
                          "result": _run([PY, "scripts/test_layer_scheduler_enforce_loss.py"])})
    out["checks"].append({"name": "ontology_scheduler",
                          "result": _run([PY, "scripts/test_ontology_scheduler.py"])})
    out["checks"].append({"name": "layer_scheduler_guard",
                          "result": _run([PY, "scripts/test_layer_scheduler_guard.py"])})
    out["checks"].append({"name": "layer_scheduler_guard_replay",
                          "result": _run([PY, "scripts/test_layer_scheduler_guard_replay.py"])})
    out["checks"].append({"name": "layer_scheduler_guard_survey",
                          "result": _run([PY, "scripts/test_layer_scheduler_guard_survey.py"])})
    out["checks"].append({"name": "state_signals",
                          "result": _run([PY, "scripts/test_state_signals.py"])})
    out["checks"].append({"name": "layer_scheduler_add",
                          "result": _run([PY, "scripts/test_layer_scheduler_add.py"])})
    out["checks"].append({"name": "layer_scheduler_add_audit",
                          "result": _run([PY, "scripts/test_layer_scheduler_add_audit.py"])})
    out["checks"].append({"name": "layer_scheduler_add_real",
                          "result": _run([PY, "scripts/test_layer_scheduler_add_real.py"])})
    out["checks"].append({"name": "traversal_goal",
                          "result": _run([PY, "scripts/test_traversal_goal.py"])})
    out["checks"].append({"name": "traversal_start_order",
                          "result": _run([PY, "scripts/test_traversal_start_order.py"])})
    out["checks"].append({"name": "traversal_start_audit",
                          "result": _run([PY, "scripts/test_traversal_start_audit.py"])})
    out["checks"].append({"name": "traversal_policy_jump",
                          "result": _run([PY, "scripts/test_traversal_policy_jump.py"])})
    out["checks"].append({"name": "layer_scheduler_descend_real",
                          "result": _run([PY, "scripts/test_layer_scheduler_descend_real.py"])})
    out["checks"].append({"name": "traversal_auto_jump",
                          "result": _run([PY, "scripts/test_traversal_auto_jump.py"])})
    out["checks"].append({"name": "layer_scheduler_ascend_real",
                          "result": _run([PY, "scripts/test_layer_scheduler_ascend_real.py"])})
    out["checks"].append({"name": "traversal_end_protection",
                          "result": _run([PY, "scripts/test_traversal_end_protection.py"])})
    out["checks"].append({"name": "layer_scheduler_dialectic_real",
                          "result": _run([PY, "scripts/test_layer_scheduler_dialectic_real.py"])})
    out["checks"].append({"name": "ontology_scheduler_goal",
                          "result": _run([PY, "scripts/test_ontology_scheduler_goal.py"])})
    out["checks"].append({"name": "traversal_layer_fidelity",
                          "result": _run([PY, "scripts/test_traversal_layer_fidelity.py"])})
    out["checks"].append({"name": "ontology_layer_fidelity",
                          "result": _run([PY, "scripts/test_ontology_layer_fidelity.py"])})
    out["checks"].append({"name": "layer_scheduler_max_added",
                          "result": _run([PY, "scripts/test_layer_scheduler_max_added.py"])})
    out["checks"].append({"name": "traversal_policy_ab",
                          "result": _run([PY, "scripts/test_traversal_policy_ab.py"])})
    out["checks"].append({"name": "zero_categories",
                          "result": _run([PY, "scripts/test_zero_categories.py"])})
    out["checks"].append({"name": "traversal_policy_same_question_ab",
                          "result": _run([PY, "scripts/test_traversal_policy_same_question_ab.py"])})
    out["checks"].append({"name": "ontology_cost",
                          "result": _run([PY, "scripts/test_ontology_cost.py"])})
    out["checks"].append({"name": "traversal_policy_select",
                          "result": _run([PY, "scripts/test_traversal_policy_select.py"])})
    out["checks"].append({"name": "ontology_policy_source",
                          "result": _run([PY, "scripts/test_ontology_policy_source.py"])})
    out["checks"].append({"name": "layer_scheduler_auto_source",
                          "result": _run([PY, "scripts/test_layer_scheduler_auto_source.py"])})
    out["checks"].append({"name": "layer_scheduler_auto_enforce",
                          "result": _run([PY, "scripts/test_layer_scheduler_auto_enforce.py"])})
    out["checks"].append({"name": "traversal_policy_route_audit",
                          "result": _run([PY, "scripts/test_traversal_policy_route_audit.py"])})
    out["checks"].append({"name": "traversal_route_saving_ab",
                          "result": _run([PY, "scripts/test_traversal_route_saving_ab.py"])})
    out["checks"].append({"name": "traversal_contract_audit",
                          "result": _run([PY, "scripts/test_traversal_contract_audit.py"])})
    out["checks"].append({"name": "policy_blind_review",
                          "result": _run([PY, "scripts/test_policy_blind_review.py"])})
    out["checks"].append({"name": "answer_integrity_audit",
                          "result": _run([PY, "scripts/test_answer_integrity_audit.py"])})
    out["checks"].append({"name": "answer_hygiene",
                          "result": _run([PY, "scripts/test_answer_hygiene.py"])})
    out["checks"].append({"name": "answer_hygiene_guard",
                          "result": _run([PY, "scripts/test_answer_hygiene_guard.py"])})
    out["checks"].append({"name": "answer_hygiene_strip",
                          "result": _run([PY, "scripts/test_answer_hygiene_strip.py"])})
    out["checks"].append({"name": "answer_hygiene_markers",
                          "result": _run([PY, "scripts/test_answer_hygiene_markers.py"])})
    out["checks"].append({"name": "answer_integrity_contradictions",
                          "result": _run([PY, "scripts/test_answer_integrity_contradictions.py"])})
    out["checks"].append({"name": "answer_hygiene_contradictions",
                          "result": _run([PY, "scripts/test_answer_hygiene_contradictions.py"])})
    out["checks"].append({"name": "clean_label",
                          "result": _run([PY, "scripts/test_clean_label.py"])})
    out["checks"].append({"name": "layer_label",
                          "result": _run([PY, "scripts/test_layer_label.py"])})
    out["checks"].append({"name": "after_label_fix",
                          "result": _run([PY, "scripts/test_after_label_fix.py"])})
    out["checks"].append({"name": "engine_clean_labels",
                          "result": _run([PY, "scripts/test_engine_clean_labels.py"])})
    out["checks"].append({"name": "dialectic_residual",
                          "result": _run([PY, "scripts/test_dialectic_residual.py"])})
    out["checks"].append({"name": "after_residual_dialectic",
                          "result": _run([PY, "scripts/test_after_residual_dialectic.py"])})
    out["checks"].append({"name": "policy_blind_review_v2",
                          "result": _run([PY, "scripts/test_policy_blind_review_v2.py"])})
    out["checks"].append({"name": "route_display",
                          "result": _run([PY, "scripts/test_route_display.py"])})
    out["checks"].append({"name": "no_actions_fallback_text",
                          "result": _run([PY, "scripts/test_no_actions_fallback_text.py"])})
    out["checks"].append({"name": "descend_after_routefix",
                          "result": _run([PY, "scripts/test_descend_after_routefix.py"])})
    out["checks"].append({"name": "answer_section",
                          "result": _run([PY, "scripts/test_answer_section.py"])})
    out["checks"].append({"name": "answer_section_real",
                          "result": _run([PY, "scripts/test_answer_section_real.py"])})
    out["checks"].append({"name": "answer_available",
                          "result": _run([PY, "scripts/test_answer_available.py"])})
    out["checks"].append({"name": "answer_available_real",
                          "result": _run([PY, "scripts/test_answer_available_real.py"])})
    out["checks"].append({"name": "local_answer_probe",
                          "result": _run([PY, "scripts/test_local_answer_probe.py"])})
    out["checks"].append({"name": "answer_capability",
                          "result": _run([PY, "scripts/test_answer_capability.py"])})
    out["checks"].append({"name": "cloud_dialectic_full",
                          "result": _run([PY, "scripts/test_cloud_dialectic_full.py"])})
    out["checks"].append({"name": "cloud_dialectic_resume2",
                          "result": _run([PY, "scripts/test_cloud_dialectic_resume2.py"])})
    out["checks"].append({"name": "cloud_dialectic_final",
                          "result": _run([PY, "scripts/test_cloud_dialectic_final.py"])})
    out["checks"].append({"name": "blind_cloud_review",
                          "result": _run([PY, "scripts/test_blind_cloud_review.py"])})
    out["checks"].append({"name": "self_defeat_guard_real",
                          "result": _run([PY, "scripts/test_self_defeat_guard_real.py"])})
    out["checks"].append({"name": "answer_candidates",
                          "result": _run([PY, "scripts/test_answer_candidates.py"])})
    out["checks"].append({"name": "answer_candidates_integration",
                          "result": _run([PY, "scripts/test_answer_candidates_integration.py"])})
    out["checks"].append({"name": "blind_cloud_candidates",
                          "result": _run([PY, "scripts/test_blind_cloud_candidates.py"])})
    out["checks"].append({"name": "answer_candidate_conflicts",
                          "result": _run([PY, "scripts/test_answer_candidate_conflicts.py"])})
    out["checks"].append({"name": "answer_candidate_conflicts_real",
                          "result": _run([PY, "scripts/test_answer_candidate_conflicts_real.py"])})
    out["checks"].append({"name": "answer_candidate_conflict_integration",
                          "result": _run([PY, "scripts/test_answer_candidate_conflict_integration.py"])})
    out["checks"].append({"name": "answer_candidate_resolution",
                          "result": _run([PY, "scripts/test_answer_candidate_resolution.py"])})
    out["checks"].append({"name": "answer_candidate_resolution_integration",
                          "result": _run([PY, "scripts/test_answer_candidate_resolution_integration.py"])})
    out["checks"].append({"name": "blind_cloud_resolution",
                          "result": _run([PY, "scripts/test_blind_cloud_resolution.py"])})
    out["checks"].append({"name": "blind_standalone",
                          "result": _run([PY, "scripts/test_blind_standalone.py"])})
    out["checks"].append({"name": "blind_standalone_v2",
                          "result": _run([PY, "scripts/test_blind_standalone_v2.py"])})
    out["checks"].append({"name": "blind_standalone_v3",
                          "result": _run([PY, "scripts/test_blind_standalone_v3.py"])})
    out["checks"].append({"name": "blind_standalone_v4",
                          "result": _run([PY, "scripts/test_blind_standalone_v4.py"])})
    out["checks"].append({"name": "blind_standalone_v5",
                          "result": _run([PY, "scripts/test_blind_standalone_v5.py"])})
    out["checks"].append({"name": "blind_standalone_v6",
                          "result": _run([PY, "scripts/test_blind_standalone_v6.py"])})
    out["checks"].append({"name": "blind_standalone_v7",
                          "result": _run([PY, "scripts/test_blind_standalone_v7.py"])})
    out["checks"].append({"name": "blind_standalone_v8",
                          "result": _run([PY, "scripts/test_blind_standalone_v8.py"])})
    out["checks"].append({"name": "blind_standalone_v9",
                          "result": _run([PY, "scripts/test_blind_standalone_v9.py"])})
    out["checks"].append({"name": "blind_standalone_v10",
                          "result": _run([PY, "scripts/test_blind_standalone_v10.py"])})
    out["checks"].append({"name": "standalone_synthesis",
                          "result": _run([PY, "scripts/test_standalone_synthesis.py"])})
    out["checks"].append({"name": "standalone_synthesize_cli",
                          "result": _run([PY, "scripts/test_standalone_synthesize_cli.py"])})
    out["checks"].append({"name": "blind_cli",
                          "result": _run([PY, "scripts/test_blind_cli.py"])})
    out["checks"].append({"name": "standalone_prompt_guard",
                          "result": _run([PY, "scripts/test_standalone_prompt_guard.py"])})
    out["checks"].append({"name": "blind_cli2",
                          "result": _run([PY, "scripts/test_blind_cli2.py"])})
    out["checks"].append({"name": "release_readiness",
                          "result": _run([PY, "scripts/test_release_readiness.py"])})
    out["checks"].append({"name": "standalone_engine_flag",
                          "result": _run([PY, "scripts/test_standalone_engine_flag.py"])})
    out["checks"].append({"name": "app_standalone_opt",
                          "result": _run([PY, "scripts/test_app_standalone_opt.py"])})
    out["checks"].append({"name": "cloud_endpoints_ascend_descend",
                          "result": _run([PY, "scripts/test_cloud_endpoints_ascend_descend.py"])})
    out["checks"].append({"name": "cloud_ascend_budget",
                          "result": _run([PY, "scripts/test_cloud_ascend_budget.py"])})
    out["checks"].append({"name": "traversal_endpoint_standard",
                          "result": _run([PY, "scripts/test_traversal_endpoint_standard.py"])})
    out["checks"].append({"name": "ascend_policy_standard_audit",
                          "result": _run([PY, "scripts/test_ascend_policy_standard_audit.py"])})
    out["checks"].append({"name": "ascend_ready_simulation",
                          "result": _run([PY, "scripts/test_ascend_ready_simulation.py"])})
    out["checks"].append({"name": "ascend_ready_simulation2",
                          "result": _run([PY, "scripts/test_ascend_ready_simulation2.py"])})
    out["checks"].append({"name": "ascend_real_final",
                          "result": _run([PY, "scripts/test_ascend_real_final.py"])})
    out["checks"].append({"name": "ascend_real_ready",
                          "result": _run([PY, "scripts/test_ascend_real_ready.py"])})
    out["checks"].append({"name": "descend_real_ready",
                          "result": _run([PY, "scripts/test_descend_real_ready.py"])})
    out["checks"].append({"name": "blind_ascend_descend",
                          "result": _run([PY, "scripts/test_blind_ascend_descend.py"])})
    out["checks"].append({"name": "self_defeat_guard_substitution",
                          "result": _run([PY, "scripts/test_self_defeat_guard_substitution.py"])})
    out["checks"].append({"name": "candidate_vs_answer_conflict",
                          "result": _run([PY, "scripts/test_candidate_vs_answer_conflict.py"])})
    out["checks"].append({"name": "relation_focus_gate",
                          "result": _run([PY, "scripts/test_relation_focus_gate.py"])})
    out["checks"].append({"name": "relation_synthesis",
                          "result": _run([PY, "scripts/test_relation_synthesis.py"])})
    out["checks"].append({"name": "blind_ascend_new_synthesis",
                          "result": _run([PY, "scripts/test_blind_ascend_new_synthesis.py"])})
    out["checks"].append({"name": "route_view",
                          "result": _run([PY, "scripts/test_route_view.py"])})
    out["checks"].append({"name": "layer_scheduler_visibility",
                          "result": _run([PY, "scripts/test_layer_scheduler_visibility.py"])})
    out["checks"].append({"name": "arbitrary_jumps",
                          "result": _run([PY, "scripts/test_arbitrary_jumps.py"])})
    out["checks"].append({"name": "arbitrary_state_jumps",
                          "result": _run([PY, "scripts/test_arbitrary_state_jumps.py"])})
    out["checks"].append({"name": "arbitrary_real_run",
                          "result": _run([PY, "scripts/test_arbitrary_real_run.py"])})
    out["checks"].append({"name": "app_route_visibility",
                          "result": _run([PY, "scripts/test_app_route_visibility.py"])})
    out["checks"].append({"name": "policy_jumps",
                          "result": _run([PY, "scripts/test_policy_jumps.py"])})
    out["checks"].append({"name": "policy_start_prefix",
                          "result": _run([PY, "scripts/test_policy_start_prefix.py"])})
    out["checks"].append({"name": "entry_variant_jumps",
                          "result": _run([PY, "scripts/test_entry_variant_jumps.py"])})
    out["checks"].append({"name": "jump_stack",
                          "result": _run([PY, "scripts/test_jump_stack.py"])})
    out["checks"].append({"name": "jump_stack_integration",
                          "result": _run([PY, "scripts/test_jump_stack_integration.py"])})
    out["checks"].append({"name": "jump_stack_resume_guard",
                          "result": _run([PY, "scripts/test_jump_stack_resume_guard.py"])})
    out["checks"].append({"name": "jump_stack_settle",
                          "result": _run([PY, "scripts/test_jump_stack_settle.py"])})
    out["checks"].append({"name": "jump_stack_final_verify",
                          "result": _run([PY, "scripts/test_jump_stack_final_verify.py"])})
    out["checks"].append({"name": "engine_bridge",
                          "result": _run([PY, "scripts/test_engine_bridge.py"])})
    out["checks"].append({"name": "engine_probe_audit",
                          "result": _run([PY, "scripts/test_engine_probe_audit.py"])})
    out["checks"].append({"name": "app_oracle_probe",
                          "result": _run([PY, "scripts/test_app_oracle_probe.py"])})
    out["checks"].append({"name": "report_v2_probe",
                          "result": _run([PY, "scripts/test_report_v2_probe.py"])})
    out["checks"].append({"name": "label_protocol",
                          "result": _run([PY, "scripts/test_label_protocol.py"])})
    out["checks"].append({"name": "joint_label_review",
                          "result": _run([PY, "scripts/test_joint_label_review.py"])})
    out["checks"].append({"name": "audit_stages",
                          "result": _run([PY, "scripts/test_audit_stages.py"])})
    out["checks"].append({"name": "publication_stage",
                          "result": _run([PY, "scripts/test_publication_stage.py"])})
    out["checks"].append({"name": "output_scheduler",
                          "result": _run([PY, "scripts/test_output_scheduler.py"])})
    out["checks"].append({"name": "output_scheduler_eval",
                          "result": _run([PY, "scripts/test_output_scheduler_eval.py"])})
    out["checks"].append({"name": "scheduler_output_review",
                          "result": _run([PY, "scripts/test_scheduler_output_review.py"])})
    out["checks"].append({"name": "output_scheduler_guard",
                          "result": _run([PY, "scripts/test_output_scheduler_guard.py"])})
    out["checks"].append({"name": "report_v2_supplement",
                          "result": _run([PY, "scripts/test_report_v2_supplement.py"])})
    out["checks"].append({"name": "app_output_schedule",
                          "result": _run([PY, "scripts/test_app_output_schedule.py"])})
    out["checks"].append({"name": "output_consistency",
                          "result": _run([PY, "scripts/test_output_consistency.py"])})
    out["checks"].append({"name": "output_modes",
                          "result": _run([PY, "scripts/test_output_modes.py"])})
    out["checks"].append({"name": "output_modes_e2e",
                          "result": _run([PY, "scripts/test_output_modes_e2e.py"])})
    out["checks"].append({"name": "output_mode_visibility",
                          "result": _run([PY, "scripts/test_output_mode_visibility.py"])})
    out["checks"].append({"name": "output_mode_review_pack",
                          "result": _run([PY, "scripts/test_output_mode_review_pack.py"])})
    out["checks"].append({"name": "external_validation",
                          "result": _run([PY, "scripts/test_external_validation.py"])})
    out["checks"].append({"name": "external_benchmark_adapter",
                          "result": _run([PY, "scripts/test_external_benchmark_adapter.py"])})
    out["checks"].append({"name": "auto_external_benchmark",
                          "result": _run([PY, "scripts/test_auto_external_benchmark.py"])})
    out["checks"].append({"name": "external_validation_visibility",
                          "result": _run([PY, "scripts/test_external_validation_visibility.py"])})
    out["checks"].append({"name": "external_validation_app",
                          "result": _run([PY, "scripts/test_external_validation_app.py"])})
    out["checks"].append({"name": "external_config",
                          "result": _run([PY, "scripts/test_external_config.py"])})
    out["checks"].append({"name": "external_libs",
                          "result": _run([PY, "scripts/test_external_libs.py"])})
    out["checks"].append({"name": "combined_signoff",
                          "result": _run([PY, "scripts/test_combined_signoff.py"])})
    out["checks"].append({"name": "trace_chain",
                          "result": _run([PY, "scripts/test_trace_chain.py"])})
    out["checks"].append({"name": "strong_trace",
                          "result": _run([PY, "scripts/test_strong_trace.py"])})
    out["checks"].append({"name": "browser_e2e_evidence",
                          "result": _run([PY, "scripts/test_browser_e2e_evidence.py"])})
    out["checks"].append({"name": "human_signoff",
                          "result": _run([PY, "scripts/test_human_signoff.py"])})
    out["checks"].append({"name": "human_reviewer_binding",
                          "result": _run([PY, "scripts/test_human_reviewer_binding.py"])})
    out["checks"].append({"name": "answer_hierarchy_app",
                          "result": _run([PY, "scripts/test_answer_hierarchy_app.py"])})
    out["checks"].append({"name": "data_hygiene",
                          "result": _run([PY, "scripts/test_data_hygiene.py"])})
    out["checks"].append({"name": "early_solve",
                          "result": _run([PY, "scripts/test_early_solve.py"])})
    out["checks"].append({"name": "pack_only_browse",
                          "result": _run([PY, "scripts/test_pack_only_browse.py"])})
    out["checks"].append({"name": "gsm8k_slice",
                          "result": _run([PY, "scripts/test_gsm8k_slice.py"])})
    out["checks"].append({"name": "final_acceptance_packet",
                          "result": _run([PY, "scripts/test_final_acceptance_packet.py"])})
    out["checks"].append({"name": "task_profile",
                          "result": _run([PY, "scripts/test_task_profile.py"])})
    out["checks"].append({"name": "quality_definition",
                          "result": _run([PY, "scripts/test_quality_definition.py"])})
    out["checks"].append({"name": "coverage_matrix",
                          "result": _run([PY, "scripts/test_coverage_matrix.py"])})
    out["checks"].append({"name": "profile_contract",
                          "result": _run([PY, "scripts/test_profile_contract.py"])})
    out["checks"].append({"name": "choice_directness",
                          "result": _run([PY, "scripts/test_choice_directness.py"])})
    out["checks"].append({"name": "choice_quality",
                          "result": _run([PY, "scripts/test_choice_quality.py"])})
    out["checks"].append({"name": "choice_stop_quality",
                          "result": _run([PY, "scripts/test_choice_stop_quality.py"])})
    out["checks"].append({"name": "multidomain_eval_report",
                          "result": _run([PY, "scripts/test_multidomain_eval_report.py"])})
    out["checks"].append({"name": "task_profile_accuracy",
                          "result": _run([PY, "scripts/test_task_profile_accuracy.py"])})
    out["checks"].append({"name": "ledger_fallback",
                          "result": _run([PY, "scripts/test_ledger_fallback.py"])})
    out["checks"].append({"name": "layer_scheduler_all_modes",
                          "result": _run([PY, "scripts/test_layer_scheduler_all_modes.py"])})
    out["checks"].append({"name": "layer_scheduler_chain",
                          "result": _run([PY, "scripts/test_layer_scheduler_chain.py"])})
    out["checks"].append({"name": "layer_scheduler_mode_matrix",
                          "result": _run([PY, "scripts/test_layer_scheduler_mode_matrix.py"])})
    out["checks"].append({"name": "design_application_matrix",
                          "result": _run([PY, "scripts/test_design_application_matrix.py"])})
    out["checks"].append({"name": "choice_solver",
                          "result": _run([PY, "scripts/test_choice_solver.py"])})
    out["checks"].append({"name": "scenario_second_rubric",
                          "result": _run([PY, "scripts/test_scenario_second_rubric.py"])})
    out["checks"].append({"name": "answer_hierarchy",
                          "result": _run([PY, "scripts/test_answer_hierarchy.py"])})
    out["checks"].append({"name": "answer_at_stop",
                          "result": _run([PY, "scripts/test_answer_at_stop.py"])})
    out["checks"].append({"name": "token_budget_reserve",
                          "result": _run([PY, "scripts/test_token_budget_reserve.py"])})
    out["checks"].append({"name": "budget_stop_contract",
                          "result": _run([PY, "scripts/test_budget_stop_contract.py"])})
    out["checks"].append({"name": "external_module_pages",
                          "result": _run([PY, "scripts/test_external_module_pages.py"])})
    out["checks"].append({"name": "dsh_agent_guardian",
                          "result": _run([PY, "scripts/test_dsh_agent_guardian.py"])})
    out["checks"].append({"name": "release_docs_consistency",
                          "result": _run([PY, "scripts/test_release_docs_consistency.py"])})
    out["checks"].append({"name": "signoff_answer_chain",
                          "result": _run([PY, "scripts/test_signoff_answer_chain.py"])})
    out["checks"].append({"name": "external_guardian",
                          "result": _run([PY, "scripts/test_external_guardian.py"])})
    out["checks"].append({"name": "external_pipeline",
                          "result": _run([PY, "scripts/test_external_pipeline.py"])})
    out["checks"].append({"name": "ai_dual_review_auto",
                          "result": _run([PY, "scripts/test_ai_dual_review_auto.py"])})
    out["checks"].append({"name": "global_hotkey",
                          "result": _run([PY, "scripts/test_global_hotkey.py"])})
    out["checks"].append({"name": "library_ui",
                          "result": _run([PY, "scripts/test_library_ui.py"])})
    out["checks"].append({"name": "external_benchmark_app",
                          "result": _run([PY, "scripts/test_external_benchmark_app.py"])})
    out["checks"].append({"name": "output_quality_improvement",
                          "result": _run([PY, "scripts/test_output_quality_improvement.py"])})
    out["checks"].append({"name": "answer_directness",
                          "result": _run([PY, "scripts/test_answer_directness.py"])})
    out["checks"].append({"name": "standalone_prompt",
                          "result": _run([PY, "scripts/test_standalone_prompt.py"])})
    out["checks"].append({"name": "external_benchmark_latest",
                          "result": _run([PY, "scripts/test_external_benchmark_latest.py"])})
    out["checks"].append({"name": "p1_p2_evidence",
                          "result": _run([PY, "scripts/test_p1_p2_evidence.py"])})
    out["checks"].append({"name": "home_center",
                          "result": _run([PY, "scripts/test_home_center.py"])})
    out["checks"].append({"name": "signoff_comment",
                          "result": _run([PY, "scripts/test_signoff_comment_display.py"])})
    out["checks"].append({"name": "power_menu",
                          "result": _run([PY, "scripts/test_power_menu_evidence.py"])})
    out["checks"].append({"name": "close_button",
                          "result": _run([PY, "scripts/test_close_button_evidence.py"])})
    out["checks"].append({"name": "explicit_close",
                          "result": _run([PY, "scripts/test_explicit_close.py"])})
    out["checks"].append({"name": "users_ui_e2e",
                          "result": _run([PY, "scripts/test_users_ui_e2e_evidence.py"])})
    out["checks"].append({"name": "clean_install",
                          "result": _run([PY, "scripts/test_clean_install_evidence.py"])})
    out["checks"].append({"name": "updater",
                          "result": _run([PY, "scripts/test_updater.py"])})
    out["checks"].append({"name": "release_2_4_1",
                          "result": _run([PY, "scripts/test_release_2_4_1.py"])})
    out["checks"].append({"name": "update_github", "result": _run([PY, "scripts/test_update_github.py"])})
    out["checks"].append({"name": "physical_offline", "result": _run([PY, "scripts/test_physical_offline_script.py"])})
    out["checks"].append({"name": "ots_upgrade", "result": _run([PY, "scripts/test_ots_upgrade_evidence.py"])})
    out["checks"].append({"name": "users_ui", "result": _run([PY, "scripts/test_users_ui.py"])})
    out["checks"].append({"name": "webauthn_e2e", "result": _run([PY, "scripts/test_webauthn_e2e_evidence.py"])})
    out["checks"].append({"name": "metrics", "result": _run([PY, "scripts/test_metrics.py"])})
    out["checks"].append({"name": "lan_tsa_tls", "result": _run([PY, "scripts/test_lan_tsa_tls.py"])})
    out["checks"].append({"name": "ots_provider", "result": _run([PY, "scripts/test_ots_provider.py"])})
    out["checks"].append({"name": "offline_e2e", "result": _run([PY, "scripts/test_offline_e2e_evidence.py"])})
    out["checks"].append({"name": "users", "result": _run([PY, "scripts/test_users.py"])})
    out["checks"].append({"name": "webauthn", "result": _run([PY, "scripts/test_webauthn.py"])})
    out["checks"].append({"name": "scheduled_e2e",
                          "result": _run([PY, "scripts/test_scheduled_e2e.py"])})
    out["checks"].append({"name": "backup_restore",
                          "result": _run([PY, "scripts/test_backup_restore.py"])})
    out["checks"].append({"name": "key_admin",
                          "result": _run([PY, "scripts/test_key_admin.py"])})
    out["checks"].append({"name": "update_check",
                          "result": _run([PY, "scripts/test_update_check.py"])})
    out["checks"].append({"name": "timestamp_fallback",
                          "result": _run([PY, "scripts/test_timestamp_fallback.py"])})
    out["checks"].append({"name": "rfc3161_public",
                          "result": _run([PY, "scripts/test_rfc3161_public.py"])})
    out["checks"].append({"name": "pending_sign_e2e",
                          "result": _run([PY, "scripts/test_pending_sign_e2e_evidence.py"])})
    out["checks"].append({"name": "signoff_annotations",
                          "result": _run([PY, "scripts/test_signoff_annotations.py"])})
    out["checks"].append({"name": "lifecycle_cleanup",
                          "result": _run([PY, "scripts/test_lifecycle_cleanup.py"])})
    out["checks"].append({"name": "browser_e2e_gate",
                          "result": _run([PY, "scripts/gate_browser_e2e.py"])})
    out["checks"].append({"name": "timestamp_anchor",
                          "result": _run([PY, "scripts/test_timestamp_anchor.py"])})
    out["checks"].append({"name": "lan_tsa",
                          "result": _run([PY, "scripts/test_lan_tsa.py"])})
    out["checks"].append({"name": "tsa_autostart",
                          "result": _run([PY, "scripts/test_tsa_autostart.py"])})
    out["checks"].append({"name": "signoff_app",
                          "result": _run([PY, "scripts/test_signoff_app.py"])})
    out["checks"].append({"name": "signoff_pipeline",
                          "result": _run([PY, "scripts/test_signoff_pipeline.py"])})
    out["checks"].append({"name": "app_version_ack",
                          "result": _run([PY, "scripts/test_app_version_ack.py"])})
    out["checks"].append({"name": "output_loss",
                          "result": _run([PY, "scripts/test_output_loss.py"])})
    out["checks"].append({"name": "validate_labels",
                          "result": _run([PY, "scripts/test_validate_labels.py"])})
    out["checks"].append({"name": "engine_locked_budget",
                          "result": _run([PY, "scripts/test_engine_locked_budget.py"])})
    out["checks"].append({"name": "oracle_probe_exec",
                          "result": _run([PY, "scripts/test_oracle_probe_exec.py"])})
    out["checks"].append({"name": "oracle_probe_knowledge",
                          "result": _run([PY, "scripts/test_oracle_probe_knowledge.py"])})
    out["checks"].append({"name": "oracle_probe_refresh",
                          "result": _run([PY, "scripts/test_oracle_probe_refresh.py"])})
    out["checks"].append({"name": "oracle_probe_live",
                          "result": _run([PY, "scripts/test_oracle_probe_live.py"])})
    out["checks"].append({"name": "probe_route_change",
                          "result": _run([PY, "scripts/test_probe_route_change.py"])})
    out["checks"].append({"name": "probe_engine_real",
                          "result": _run([PY, "scripts/test_probe_engine_real_e2e.py"])})
    out["checks"].append({"name": "policy_frame_return",
                          "result": _run([PY, "scripts/test_policy_frame_return.py"])})
    out["checks"].append({"name": "policy_force_rerun",
                          "result": _run([PY, "scripts/test_policy_force_rerun.py"])})
    out["checks"].append({"name": "frame_routing_dry",
                          "result": _run([PY, "scripts/test_frame_routing_dry.py"])})
    out["checks"].append({"name": "dialectic_entries_dry",
                          "result": _run([PY, "scripts/test_dialectic_entries_dry.py"])})
    out["checks"].append({"name": "nested_policy_dry",
                          "result": _run([PY, "scripts/test_nested_policy_dry.py"])})
    out["checks"].append({"name": "entry_switch_dry",
                          "result": _run([PY, "scripts/test_entry_switch_dry.py"])})
    out["checks"].append({"name": "readout_catalog",
                          "result": _run([PY, "scripts/test_readout_catalog.py"])})
    out["checks"].append({"name": "readout_api_evidence",
                          "result": _run([PY, "scripts/test_readout_api_evidence.py"])})
    out["checks"].append({"name": "app_version_entry_live",
                          "result": _run([PY, "scripts/test_app_version_entry_live.py"])})
    out["checks"].append({"name": "cloud_dialectic_start_real",
                          "result": _run([PY, "scripts/test_cloud_dialectic_start_real.py"])})
    out["checks"].append({"name": "dashboard_readout_live",
                          "result": _run([PY, "scripts/test_dashboard_readout_live.py"])})
    out["checks"].append({"name": "layer_one_round_visit",
                          "result": _run([PY, "scripts/test_layer_one_round_visit.py"])})
    out["checks"].append({"name": "layer_one_round_real",
                          "result": _run([PY, "scripts/test_layer_one_round_real.py"])})
    out["checks"].append({"name": "revisit_one_round_dry",
                          "result": _run([PY, "scripts/test_revisit_one_round_dry.py"])})
    out["checks"].append({"name": "nested_policy_one_round_dry",
                          "result": _run([PY, "scripts/test_nested_policy_one_round_dry.py"])})
    out["checks"].append({"name": "one_round_full_real",
                          "result": _run([PY, "scripts/test_one_round_full_real.py"])})
    out["checks"].append({"name": "real_route_matrix_after_recharge",
                          "result": _run([PY, "scripts/test_real_route_matrix_after_recharge.py"])})
    out["checks"].append({"name": "app_cloud_e2e",
                          "result": _run([PY, "scripts/test_app_cloud_e2e.py"])})
    out["checks"].append({"name": "real_policy_jump_subgoal",
                          "result": _run([PY, "scripts/test_real_policy_jump_subgoal.py"])})
    out["checks"].append({"name": "real_answer_contract_repair",
                          "result": _run([PY, "scripts/test_real_answer_contract_repair.py"])})
    out["checks"].append({"name": "real_contract_repair_dialectic",
                          "result": _run([PY, "scripts/test_real_contract_repair_dialectic.py"])})
    out["checks"].append({"name": "contract_repair2_probe",
                          "result": _run([PY, "scripts/test_contract_repair2_probe.py"])})
    out["checks"].append({"name": "real_repair_full_dialectic",
                          "result": _run([PY, "scripts/test_real_repair_full_dialectic.py"])})
    out["checks"].append({"name": "real_multiround_attempt",
                          "result": _run([PY, "scripts/test_real_multiround_attempt.py"])})
    out["checks"].append({"name": "cross_model_review",
                          "result": _run([PY, "scripts/test_cross_model_review.py"])})
    out["checks"].append({"name": "cross_review_committed",
                          "result": _run([PY, "scripts/test_cross_review_committed.py"])})
    out["checks"].append({"name": "external_blind_review",
                          "result": _run([PY, "scripts/test_external_blind_review.py"])})
    out["checks"].append({"name": "state_driven_jump_simulation",
                          "result": _run([PY, "scripts/test_state_driven_jump_simulation.py"])})
    out["checks"].append({"name": "layer_spiral_simulation",
                          "result": _run([PY, "scripts/test_layer_spiral_simulation.py"])})
    out["checks"].append({"name": "thesis_convergence",
                          "result": _run([PY, "scripts/test_thesis_convergence.py"])})
    out["checks"].append({"name": "real_state_driven_jump",
                          "result": _run([PY, "scripts/test_real_state_driven_jump.py"])})
    out["checks"].append({"name": "real_thesis_convergence",
                          "result": _run([PY, "scripts/test_real_thesis_convergence.py"])})
    out["checks"].append({"name": "readout_thesis",
                          "result": _run([PY, "scripts/test_readout_thesis.py"])})
    out["checks"].append({"name": "route_contract_simulation",
                          "result": _run([PY, "scripts/test_route_contract_simulation.py"])})
    out["checks"].append({"name": "readout_route_contract",
                          "result": _run([PY, "scripts/test_readout_route_contract.py"])})
    out["checks"].append({"name": "policy_auto_simulation",
                          "result": _run([PY, "scripts/test_policy_auto_simulation.py"])})
    out["checks"].append({"name": "real_policy_auto_attempt",
                          "result": _run([PY, "scripts/test_real_policy_auto_attempt.py"])})
    out["checks"].append({"name": "policy_frame_return_simulation",
                          "result": _run([PY, "scripts/test_policy_frame_return_simulation.py"])})
    out["checks"].append({"name": "real_policy_auto_complete",
                          "result": _run([PY, "scripts/test_real_policy_auto_complete.py"])})
    out["checks"].append({"name": "solve_stop_simulation",
                          "result": _run([PY, "scripts/test_solve_stop_simulation.py"])})
    out["checks"].append({"name": "real_solve_stop",
                          "result": _run([PY, "scripts/test_real_solve_stop.py"])})
    out["checks"].append({"name": "readout_solve_stop",
                          "result": _run([PY, "scripts/test_readout_solve_stop.py"])})
    out["checks"].append({"name": "two_level_spiral_simulation",
                          "result": _run([PY, "scripts/test_two_level_spiral_simulation.py"])})
    out["checks"].append({"name": "small_spiral_default",
                          "result": _run([PY, "scripts/test_small_spiral_default.py"])})
    out["checks"].append({"name": "real_small_spiral",
                          "result": _run([PY, "scripts/test_real_small_spiral.py"])})
    out["checks"].append({"name": "minimal_big_spiral_simulation",
                          "result": _run([PY, "scripts/test_minimal_big_spiral_simulation.py"])})
    out["checks"].append({"name": "big_spiral_runner",
                          "result": _run([PY, "scripts/test_big_spiral_runner.py"])})
    out["checks"].append({"name": "big_spiral_cli",
                          "result": _run([PY, "scripts/test_big_spiral_cli.py"])})
    out["checks"].append({"name": "big_spiral_real",
                          "result": _run([PY, "scripts/test_big_spiral_real.py"])})
    out["checks"].append({"name": "big_spiral_switch_real",
                          "result": _run([PY, "scripts/test_big_spiral_switch_real.py"])})
    out["checks"].append({"name": "big_spiral_cycle",
                          "result": _run([PY, "scripts/test_big_spiral_cycle.py"])})
    out["checks"].append({"name": "route_selector",
                          "result": _run([PY, "scripts/test_route_selector.py"])})
    out["checks"].append({"name": "paused_resume",
                          "result": _run([PY, "scripts/test_paused_resume.py"])})
    out["checks"].append({"name": "paused_real",
                          "result": _run([PY, "scripts/test_paused_real.py"])})
    out["checks"].append({"name": "resume_real",
                          "result": _run([PY, "scripts/test_resume_real.py"])})
    out["checks"].append({"name": "resume_complete_real",
                          "result": _run([PY, "scripts/test_resume_complete_real.py"])})
    out["checks"].append({"name": "ckpt_binding",
                          "result": _run([PY, "scripts/test_ckpt_binding.py"])})
    out["checks"].append({"name": "small_spiral_unfinished",
                          "result": _run([PY, "scripts/test_small_spiral_unfinished.py"])})
    out["checks"].append({"name": "switch_converge_replay",
                          "result": _run([PY, "scripts/test_switch_converge_replay.py"])})
    out["checks"].append({"name": "minimal_engine_wiring",
                          "result": _run([PY, "scripts/test_minimal_engine_wiring.py"])})
    out["checks"].append({"name": "deferred_stop_reason",
                          "result": _run([PY, "scripts/test_deferred_stop_reason.py"])})
    out["checks"].append({"name": "deferred_real",
                          "result": _run([PY, "scripts/test_deferred_real.py"])})
    out["checks"].append({"name": "natural_real",
                          "result": _run([PY, "scripts/test_natural_real.py"])})
    out["checks"].append({"name": "multiresume_real",
                          "result": _run([PY, "scripts/test_multiresume_real.py"])})
    out["checks"].append({"name": "p6_fallback",
                          "result": _run([PY, "scripts/test_p6_fallback.py"])})
    out["checks"].append({"name": "p3_live_switch_converge",
                          "result": _run([PY, "scripts/test_p3_live_switch_converge.py"])})
    out["checks"].append({"name": "boundary_matrix",
                          "result": _run([PY, "scripts/test_boundary_matrix.py"])})
    out["checks"].append({"name": "p5_package",
                          "result": _run([PY, "scripts/test_p5_package.py"])})
    out["checks"].append({"name": "granular_evidence",
                          "result": _run([PY, "scripts/test_granular_evidence.py"])})
    out["checks"].append({"name": "state_jump_policy",
                          "result": _run([PY, "scripts/test_state_jump_policy.py"])})
    out["checks"].append({"name": "route_bandit",
                          "result": _run([PY, "scripts/test_route_bandit.py"])})
    out["checks"].append({"name": "route_portfolio",
                          "result": _run([PY, "scripts/test_route_portfolio.py"])})
    out["checks"].append({"name": "state_jump_engine",
                          "result": _run([PY, "scripts/test_state_jump_engine.py"])})
    out["checks"].append({"name": "state_explore_real",
                          "result": _run([PY, "scripts/test_state_explore_real.py"])})
    out["checks"].append({"name": "goal_directed",
                          "result": _run([PY, "scripts/test_goal_directed.py"])})
    out["checks"].append({"name": "goal_jump_engine",
                          "result": _run([PY, "scripts/test_goal_jump_engine.py"])})
    out["checks"].append({"name": "goal_jump_real",
                          "result": _run([PY, "scripts/test_goal_jump_real.py"])})
    out["checks"].append({"name": "goal_result_real",
                          "result": _run([PY, "scripts/test_goal_result_real.py"])})
    out["checks"].append({"name": "meta_strategy",
                          "result": _run([PY, "scripts/test_meta_strategy.py"])})
    out["checks"].append({"name": "subgoal_signal",
                          "result": _run([PY, "scripts/test_subgoal_signal.py"])})
    out["checks"].append({"name": "subgoal_pack",
                          "result": _run([PY, "scripts/test_subgoal_pack.py"])})
    out["checks"].append({"name": "subgoal_selector_real",
                          "result": _run([PY, "scripts/test_subgoal_selector_real.py"])})
    out["checks"].append({"name": "dgtf_oracle",
                          "result": _run([PY, "scripts/test_dgtf_oracle.py"])})
    out["checks"].append({"name": "dgtf_oracle_real",
                          "result": _run([PY, "scripts/test_dgtf_oracle_real.py"])})
    out["checks"].append({"name": "dgtf_oracle_p3",
                          "result": _run([PY, "scripts/test_dgtf_oracle_p3.py"])})
    out["checks"].append({"name": "dgtf_oracle_sweep",
                          "result": _run([PY, "scripts/test_dgtf_oracle_sweep.py"])})
    out["checks"].append({"name": "dgtf_oracle_jump",
                          "result": _run([PY, "scripts/test_dgtf_oracle_jump.py"])})
    out["checks"].append({"name": "oracle_jumps_real",
                          "result": _run([PY, "scripts/test_oracle_jumps_real.py"])})
    out["checks"].append({"name": "view_metadata",
                          "result": _run([PY, "scripts/test_view_metadata.py"])})
    out["checks"].append({"name": "oracle_jumps_i5_pass",
                          "result": _run([PY, "scripts/test_oracle_jumps_i5_pass.py"])})
    out["checks"].append({"name": "oracle_sources",
                          "result": _run([PY, "scripts/test_oracle_sources.py"])})
    out["checks"].append({"name": "oracle_sources_calibrated",
                          "result": _run([PY, "scripts/test_oracle_sources_calibrated.py"])})
    out["checks"].append({"name": "dgtf_oracle_fused",
                          "result": _run([PY, "scripts/test_dgtf_oracle_fused.py"])})
    out["checks"].append({"name": "oracle_task_state",
                          "result": _run([PY, "scripts/test_oracle_task_state.py"])})
    out["checks"].append({"name": "oracle_jump_arbitrary",
                          "result": _run([PY, "scripts/test_oracle_jump_arbitrary.py"])})
    out["checks"].append({"name": "oracle_jump_policy",
                          "result": _run([PY, "scripts/test_oracle_jump_policy.py"])})
    out["checks"].append({"name": "oracle_jump_consistency",
                          "result": _run([PY, "scripts/test_oracle_jump_consistency.py"])})
    out["checks"].append({"name": "oracle_fused_real",
                          "result": _run([PY, "scripts/test_oracle_fused_real.py"])})
    out["checks"].append({"name": "oracle_case_matrix",
                          "result": _run([PY, "scripts/test_oracle_case_matrix.py"])})
    out["checks"].append({"name": "oracle_stats_n4",
                          "result": _run([PY, "scripts/test_oracle_stats_n4.py"])})
    out["checks"].append({"name": "oracle_switch_rule",
                          "result": _run([PY, "scripts/test_oracle_switch_rule.py"])})
    out["checks"].append({"name": "real_scenario_sim",
                          "result": _run([PY, "scripts/test_real_scenario_sim.py"])})
    out["checks"].append({"name": "historical_i5",
                          "result": _run([PY, "scripts/test_historical_i5.py"])})
    out["checks"].append({"name": "default_fused",
                          "result": _run([PY, "scripts/test_default_fused.py"])})
    out["checks"].append({"name": "history_repair",
                          "result": _run([PY, "scripts/test_history_repair.py"])})
    out["checks"].append({"name": "concurrency",
                          "result": _run([PY, "scripts/test_concurrency.py"])})
    out["checks"].append({"name": "ops_panel",
                          "result": _run([PY, "scripts/test_ops_panel.py"])})
    out["checks"].append({"name": "real_dual",
                          "result": _run([PY, "scripts/test_real_dual.py"])})
    out["checks"].append({"name": "real_dual_converged",
                          "result": _run([PY, "scripts/test_real_dual_converged.py"])})
    out["checks"].append({"name": "paused_ui",
                          "result": _run([PY, "scripts/test_paused_ui.py"])})
    out["checks"].append({"name": "budget_guard",
                          "result": _run([PY, "scripts/test_budget_guard.py"])})
    out["checks"].append({"name": "paused_e2e",
                          "result": _run([PY, "scripts/test_paused_e2e.py"])})
    out["checks"].append({"name": "md_design",
                          "result": _run([PY, "scripts/test_md_design.py"])})
    out["checks"].append({"name": "oracle_online",
                          "result": _run([PY, "scripts/test_oracle_online_calibration.py"])})
    out["checks"].append({"name": "online_oracle_integration",
                          "result": _run([PY, "scripts/test_online_oracle_integration.py"])})
    out["checks"].append({"name": "online_guard",
                          "result": _run([PY, "scripts/test_online_oracle_guard.py"])})
    out["checks"].append({"name": "real_online_oracle",
                          "result": _run([PY, "scripts/test_real_online_oracle.py"])})
    out["checks"].append({"name": "real_batch_low",
                          "result": _run([PY, "scripts/test_real_batch_low.py"])})
    out["checks"].append({"name": "real_n20",
                          "result": _run([PY, "scripts/test_real_n20.py"])})
    out["checks"].append({"name": "real_paired",
                          "result": _run([PY, "scripts/test_real_paired.py"])})
    out["checks"].append({"name": "real_paired_quality",
                          "result": _run([PY, "scripts/test_real_paired_quality.py"])})
    out["checks"].append({"name": "real_paired_quality_proxy",
                          "result": _run([PY, "scripts/test_real_paired_quality_proxy.py"])})
    out["checks"].append({"name": "confidence_gate",
                          "result": _run([PY, "scripts/test_oracle_confidence_gate.py"])})
    out["checks"].append({"name": "active_probe",
                          "result": _run([PY, "scripts/test_oracle_active_probe.py"])})
    out["checks"].append({"name": "real_consistency",
                          "result": _run([PY, "scripts/test_oracle_real_consistency.py"])})
    out["checks"].append({"name": "dgtf_oracle_cli",
                          "result": _run([PY, "scripts/test_dgtf_oracle_cli.py"])})
    out["checks"].append({"name": "big_spiral_selector_real",
                          "result": _run([PY, "scripts/test_big_spiral_selector_real.py"])})
    out["checks"].append({"name": "readout_repair",
                          "result": _run([PY, "scripts/test_readout_repair.py"])})
    out["checks"].append({"name": "blind_review_repair",
                          "result": _run([PY, "scripts/test_blind_review_repair.py"])})
    out["checks"].append({"name": "blind_review_direct",
                          "result": _run([PY, "scripts/test_blind_review_direct.py"])})
    out["checks"].append({"name": "soul_acceptance",
                          "result": _run([PY, "scripts/acceptance_dgtf_soul.py"])})
    out["checks"].append({"name": "route_matrix_dry",
                          "result": _run([PY, "scripts/test_route_matrix_dry.py"])})
    out["checks"].append({"name": "zero_cloud_e2e",
                          "result": _run([PY, "scripts/test_zero_cloud_e2e.py"])})
    out["checks"].append({"name": "visit_contract_dry",
                          "result": _run([PY, "scripts/test_visit_contract_dry.py"])})
    out["checks"].append({"name": "state_machine_simulation",
                          "result": _run([PY, "scripts/test_state_machine_simulation.py"])})
    out["checks"].append({"name": "layer_instances_present",
                          "result": _run([PY, "scripts/test_layer_instances_present.py"])})
    out["checks"].append({"name": "task_scenario_simulation",
                          "result": _run([PY, "scripts/test_task_scenario_simulation.py"])})
    out["checks"].append({"name": "readout_visit_contract",
                          "result": _run([PY, "scripts/test_readout_visit_contract.py"])})
    out["checks"].append({"name": "answer_contract_audit",
                          "result": _run([PY, "scripts/test_answer_contract_audit.py"])})
    out["checks"].append({"name": "answer_contract_gate",
                          "result": _run([PY, "scripts/test_answer_contract_gate.py"])})
    out["checks"].append({"name": "falsifier_requirement",
                          "result": _run([PY, "scripts/test_falsifier_requirement.py"])})
    out["checks"].append({"name": "dialectic_start_real",
                          "result": _run([PY, "scripts/test_dialectic_start_real.py"])})
    blind = ROOT / "docs" / "blind_v1_results.json"
    out["blind_evidence"] = None
    if blind.is_file():
        bd = json.loads(blind.read_text(encoding="utf-8", errors="replace"))
        out["blind_evidence"] = {"n": bd.get("n"), "pass": bd.get("pass"),
                                 "fail": bd.get("fail"), "ok": bd.get("fail") == 0}
    review = ROOT / "docs" / "blind_review_v1" / "scores_summary.json"
    out["external_review"] = None
    if review.is_file():
        rd = json.loads(review.read_text(encoding="utf-8", errors="replace"))
        out["external_review"] = {"status": "scored", "n": rd.get("n"),
                                   "mean": rd.get("mean")}
    else:
        out["external_review"] = {"status": "pending", "reason": "no scores.csv"}
    tr = ROOT / "docs" / "truncation_audit_latest.json"
    out["truncation_audit"] = None
    if tr.is_file():
        td = json.loads(tr.read_text(encoding="utf-8", errors="replace"))
        out["truncation_audit"] = {"n": td.get("n"), "i6_fail_n": td.get("i6_fail_n")}
    claims = ROOT / "docs" / "claims_ledger.md"
    out["claims_ledger"] = claims.is_file()
    out["claims_has_speculative"] = bool(
        claims.is_file() and "speculative" in claims.read_text(encoding="utf-8", errors="replace"))
    bad = [c for c in out["checks"] if c["result"]["rc"] != 0]
    out["pass"] = len(out["checks"]) - len(bad)
    out["fail"] = len(bad)
    out["ok"] = ((not bad) and out["claims_ledger"]
                 and out["claims_has_speculative"]
                 and bool((out.get("blind_evidence") or {}).get("ok")))
    print(json.dumps({"ts": ts, "pass": out["pass"], "fail": out["fail"],
                      "claims_ledger": out["claims_ledger"],
                      "claims_has_speculative": out["claims_has_speculative"],
                      "blind_evidence": out.get("blind_evidence"),
                      "external_review": out.get("external_review"),
                      "truncation_audit": out.get("truncation_audit"),
                      "ok": out["ok"]}, ensure_ascii=False, indent=1))
    for c in out["checks"]:
        print(c["name"], "rc=", c["result"]["rc"], "|", c["result"]["stdout_tail"].splitlines()[-1] if c["result"]["stdout_tail"] else "")
    if args.json:
        p = ROOT / args.json
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("out ->", p)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

