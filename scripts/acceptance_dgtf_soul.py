# -*- coding: utf-8 -*-
"""DGTF soul acceptance (offline/no API).

验收目标：三入口路线、层一圈默认、小目标多圈、App 读数台、版本入口、
以及已有真跑证据。真实 API 不在本验收内，避免余额不足时误触发。
"""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path('.').resolve()
PY = sys.executable

CHECKS = [
    ('layer_one_round_source', ['scripts/test_layer_one_round_visit.py']),
    ('revisit_one_round_dry', ['scripts/test_revisit_one_round_dry.py']),
    ('nested_policy_one_round_dry', ['scripts/test_nested_policy_one_round_dry.py']),
    ('one_round_full_real_evidence', ['scripts/test_one_round_full_real.py']),
    ('real_route_matrix_after_recharge', ['scripts/test_real_route_matrix_after_recharge.py']),
    ('app_cloud_e2e', ['scripts/test_app_cloud_e2e.py']),
    ('real_policy_jump_subgoal', ['scripts/test_real_policy_jump_subgoal.py']),
    ('real_answer_contract_repair', ['scripts/test_real_answer_contract_repair.py']),
    ('real_contract_repair_dialectic', ['scripts/test_real_contract_repair_dialectic.py']),
    ('contract_repair2_probe', ['scripts/test_contract_repair2_probe.py']),
    ('real_repair_full_dialectic', ['scripts/test_real_repair_full_dialectic.py']),
    ('real_multiround_attempt', ['scripts/test_real_multiround_attempt.py']),
    ('cross_model_review', ['scripts/test_cross_model_review.py']),
    ('cross_review_committed', ['scripts/test_cross_review_committed.py']),
    ('external_blind_review', ['scripts/test_external_blind_review.py']),
    ('state_driven_jump_simulation', ['scripts/test_state_driven_jump_simulation.py']),
    ('layer_spiral_simulation', ['scripts/test_layer_spiral_simulation.py']),
    ('thesis_convergence', ['scripts/test_thesis_convergence.py']),
    ('real_state_driven_jump', ['scripts/test_real_state_driven_jump.py']),
    ('real_thesis_convergence', ['scripts/test_real_thesis_convergence.py']),
    ('readout_thesis', ['scripts/test_readout_thesis.py']),
    ('route_contract_simulation', ['scripts/test_route_contract_simulation.py']),
    ('readout_route_contract', ['scripts/test_readout_route_contract.py']),
    ('policy_auto_simulation', ['scripts/test_policy_auto_simulation.py']),
    ('real_policy_auto_attempt', ['scripts/test_real_policy_auto_attempt.py']),
    ('policy_frame_return_simulation', ['scripts/test_policy_frame_return_simulation.py']),
    ('real_policy_auto_complete', ['scripts/test_real_policy_auto_complete.py']),
    ('solve_stop_simulation', ['scripts/test_solve_stop_simulation.py']),
    ('real_solve_stop', ['scripts/test_real_solve_stop.py']),
    ('readout_solve_stop', ['scripts/test_readout_solve_stop.py']),
    ('two_level_spiral_simulation', ['scripts/test_two_level_spiral_simulation.py']),
    ('small_spiral_default', ['scripts/test_small_spiral_default.py']),
    ('real_small_spiral', ['scripts/test_real_small_spiral.py']),
    ('minimal_big_spiral_simulation', ['scripts/test_minimal_big_spiral_simulation.py']),
    ('big_spiral_runner', ['scripts/test_big_spiral_runner.py']),
    ('big_spiral_cli', ['scripts/test_big_spiral_cli.py']),
    ('big_spiral_real', ['scripts/test_big_spiral_real.py']),
    ('big_spiral_switch_real', ['scripts/test_big_spiral_switch_real.py']),
    ('big_spiral_cycle', ['scripts/test_big_spiral_cycle.py']),
    ('route_selector', ['scripts/test_route_selector.py']),
    ('paused_resume', ['scripts/test_paused_resume.py']),
    ('paused_real', ['scripts/test_paused_real.py']),
    ('resume_real', ['scripts/test_resume_real.py']),
    ('resume_complete_real', ['scripts/test_resume_complete_real.py']),
    ('ckpt_binding', ['scripts/test_ckpt_binding.py']),
    ('small_spiral_unfinished', ['scripts/test_small_spiral_unfinished.py']),
    ('switch_converge_replay', ['scripts/test_switch_converge_replay.py']),
    ('minimal_engine_wiring', ['scripts/test_minimal_engine_wiring.py']),
    ('deferred_stop_reason', ['scripts/test_deferred_stop_reason.py']),
    ('deferred_real', ['scripts/test_deferred_real.py']),
    ('natural_real', ['scripts/test_natural_real.py']),
    ('multiresume_real', ['scripts/test_multiresume_real.py']),
    ('p6_fallback', ['scripts/test_p6_fallback.py']),
    ('p3_live_switch_converge', ['scripts/test_p3_live_switch_converge.py']),
    ('boundary_matrix', ['scripts/test_boundary_matrix.py']),
    ('p5_package', ['scripts/test_p5_package.py']),
    ('granular_evidence', ['scripts/test_granular_evidence.py']),
    ('state_jump_policy', ['scripts/test_state_jump_policy.py']),
    ('route_bandit', ['scripts/test_route_bandit.py']),
    ('route_portfolio', ['scripts/test_route_portfolio.py']),
    ('state_jump_engine', ['scripts/test_state_jump_engine.py']),
    ('state_explore_real', ['scripts/test_state_explore_real.py']),
    ('goal_directed', ['scripts/test_goal_directed.py']),
    ('goal_jump_engine', ['scripts/test_goal_jump_engine.py']),
    ('goal_jump_real', ['scripts/test_goal_jump_real.py']),
    ('goal_result_real', ['scripts/test_goal_result_real.py']),
    ('meta_strategy', ['scripts/test_meta_strategy.py']),
    ('subgoal_signal', ['scripts/test_subgoal_signal.py']),
    ('subgoal_pack', ['scripts/test_subgoal_pack.py']),
    ('subgoal_selector_real', ['scripts/test_subgoal_selector_real.py']),
    ('dgtf_oracle', ['scripts/test_dgtf_oracle.py']),
    ('dgtf_oracle_real', ['scripts/test_dgtf_oracle_real.py']),
    ('dgtf_oracle_p3', ['scripts/test_dgtf_oracle_p3.py']),
    ('dgtf_oracle_sweep', ['scripts/test_dgtf_oracle_sweep.py']),
    ('dgtf_oracle_jump', ['scripts/test_dgtf_oracle_jump.py']),
    ('oracle_jumps_real', ['scripts/test_oracle_jumps_real.py']),
    ('view_metadata', ['scripts/test_view_metadata.py']),
    ('oracle_jumps_i5_pass', ['scripts/test_oracle_jumps_i5_pass.py']),
    ('oracle_sources', ['scripts/test_oracle_sources.py']),
    ('oracle_sources_calibrated', ['scripts/test_oracle_sources_calibrated.py']),
    ('dgtf_oracle_fused', ['scripts/test_dgtf_oracle_fused.py']),
    ('oracle_task_state', ['scripts/test_oracle_task_state.py']),
    ('oracle_jump_arbitrary', ['scripts/test_oracle_jump_arbitrary.py']),
    ('oracle_jump_policy', ['scripts/test_oracle_jump_policy.py']),
    ('oracle_jump_consistency', ['scripts/test_oracle_jump_consistency.py']),
    ('oracle_fused_real', ['scripts/test_oracle_fused_real.py']),
    ('oracle_case_matrix', ['scripts/test_oracle_case_matrix.py']),
    ('oracle_stats_n4', ['scripts/test_oracle_stats_n4.py']),
    ('oracle_switch_rule', ['scripts/test_oracle_switch_rule.py']),
    ('real_scenario_sim', ['scripts/test_real_scenario_sim.py']),
    ('historical_i5', ['scripts/test_historical_i5.py']),
    ('default_fused', ['scripts/test_default_fused.py']),
    ('history_repair', ['scripts/test_history_repair.py']),
    ('concurrency', ['scripts/test_concurrency.py']),
    ('ops_panel', ['scripts/test_ops_panel.py']),
    ('real_dual', ['scripts/test_real_dual.py']),
    ('real_dual_converged', ['scripts/test_real_dual_converged.py']),
    ('paused_ui', ['scripts/test_paused_ui.py']),
    ('budget_guard', ['scripts/test_budget_guard.py']),
    ('paused_e2e', ['scripts/test_paused_e2e.py']),
    ('md_design', ['scripts/test_md_design.py']),
    ('oracle_online', ['scripts/test_oracle_online_calibration.py']),
    ('online_oracle_integration', ['scripts/test_online_oracle_integration.py']),
    ('online_guard', ['scripts/test_online_oracle_guard.py']),
    ('real_online_oracle', ['scripts/test_real_online_oracle.py']),
    ('real_batch_low', ['scripts/test_real_batch_low.py']),
    ('real_n20', ['scripts/test_real_n20.py']),
    ('real_paired', ['scripts/test_real_paired.py']),
    ('real_paired_quality', ['scripts/test_real_paired_quality.py']),
    ('real_paired_quality_proxy', ['scripts/test_real_paired_quality_proxy.py']),
    ('confidence_gate', ['scripts/test_oracle_confidence_gate.py']),
    ('active_probe', ['scripts/test_oracle_active_probe.py']),
    ('real_consistency', ['scripts/test_oracle_real_consistency.py']),
    ('dgtf_oracle_cli', ['scripts/test_dgtf_oracle_cli.py']),
    ('big_spiral_selector_real', ['scripts/test_big_spiral_selector_real.py']),
    ('readout_repair', ['scripts/test_readout_repair.py']),
    ('blind_review_repair', ['scripts/test_blind_review_repair.py']),
    ('blind_review_direct', ['scripts/test_blind_review_direct.py']),
    ('layer_one_round_real_evidence', ['scripts/test_layer_one_round_real.py']),
    ('app_version_entry_live', ['scripts/test_app_version_entry_live.py']),
    ('dashboard_readout_live', ['scripts/test_dashboard_readout_live.py']),
    ('readout_api_evidence', ['scripts/test_readout_api_evidence.py']),
    ('route_visibility', ['scripts/test_app_route_visibility.py']),
    ('route_matrix_dry', ['scripts/test_route_matrix_dry.py']),
    ('zero_cloud_e2e', ['scripts/test_zero_cloud_e2e.py']),
    ('visit_contract_dry', ['scripts/test_visit_contract_dry.py']),
    ('visit_contract_unit', ['scripts/test_visit_contract.py']),
    ('state_machine_simulation', ['scripts/test_state_machine_simulation.py']),
    ('layer_instances_present', ['scripts/test_layer_instances_present.py']),
    ('task_scenario_simulation', ['scripts/test_task_scenario_simulation.py']),
    ('readout_visit_contract', ['scripts/test_readout_visit_contract.py']),
    ('answer_contract_audit', ['scripts/test_answer_contract_audit.py']),
    ('answer_contract_gate', ['scripts/test_answer_contract_gate.py']),
    ('falsifier_requirement', ['scripts/test_falsifier_requirement.py']),
]

def run(cmd):
    p = subprocess.run([PY] + cmd, cwd=str(ROOT), text=True,
                       capture_output=True, encoding='utf-8', errors='replace')
    return {'cmd': cmd, 'rc': p.returncode,
            'stdout_tail': (p.stdout or '')[-500:],
            'stderr_tail': (p.stderr or '')[-500:], 'ok': p.returncode == 0}

def main():
    results = []
    for name, cmd in CHECKS:
        r = run(cmd)
        results.append({'name': name, **r})
    engine = ROOT / 'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py'
    src = engine.read_text(encoding='utf-8', errors='replace')
    static = {
        'DGTF_LAYER_ONE_ROUND': 'DGTF_LAYER_ONE_ROUND' in src,
        'DGTF_LAYER_SUBGOAL_MAX': 'DGTF_LAYER_SUBGOAL_MAX' in src,
        '_visit_subgoal': '_visit_subgoal' in src,
        'subgoal_why_jump': '本次层访问小目标' in src,
        'dialectic_start_contract': (lambda t: 'start_layers' in t and 'reached_end' in t)((ROOT / 'dgtf_engine/dgtf_v2/traversal_goal.py').read_text(encoding='utf-8', errors='replace')),
    }
    app = ROOT / 'dgtf_app/server.py'
    app_src = app.read_text(encoding='utf-8', errors='replace')
    import re
    m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', app_src)
    app_version = m.group(1) if m else ''
    static['app_version'] = app_version
    static['app_version_ok'] = tuple(int(x) for x in re.findall(r'\d+', app_version)[:3]) >= (2, 3, 15)
    ok = all(r['ok'] for r in results) and all(v for k, v in static.items()
             if k not in ('app_version',))
    out = {
        'schema': 'dgtf.soul_acceptance.v1',
        'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
        'ok': bool(ok),
        'checks': results,
        'static': static,
        'real_api': 'not run (DeepSeek 402 insufficient balance)',
        'philosophical_goal': 'unproven; engineering runtime only',
    }
    p = ROOT / 'docs/acceptance_dgtf_soul_latest.json'
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'ok': ok, 'passed': sum(1 for r in results if r['ok']),
                      'total': len(results), 'static': static}, ensure_ascii=False))
    for r in results:
        print(('PASS' if r['ok'] else 'FAIL'), r['name'])
        if not r['ok']:
            print(r['stdout_tail'])
            print(r['stderr_tail'])
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
