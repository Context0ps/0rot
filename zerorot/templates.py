import json
from typing import Dict, Any, Tuple, List

class ZeroRotTemplateGenerator:
    """
    Universal Schema Factory for 0(rot).
    Generates optimized JSON blueprints and strict guardrail paths for diverse AI workloads.
    """
    
    @staticmethod
    def generate(workload_type: str, session_id: str = "zerorot_active_run") -> Tuple[Dict[str, Any], List[str]]:
        workload_type = workload_type.lower().strip()
        if workload_type == "devops":
            return ZeroRotTemplateGenerator._devops(session_id)
        elif workload_type == "data_pipeline":
            return ZeroRotTemplateGenerator._data_pipeline(session_id)
        elif workload_type == "customer_support":
            return ZeroRotTemplateGenerator._customer_support(session_id)
        elif workload_type == "financial_risk":
            return ZeroRotTemplateGenerator._financial_risk(session_id)
        else:
            return ZeroRotTemplateGenerator._generic_baseline(session_id)

    @staticmethod
    def _generic_baseline(session_id: str) -> Tuple[Dict[str, Any], List[str]]:
        schema = {
            "meta": {
                "session_id": session_id,
                "workflow_type": "GENERIC_LOOP",
                "step_counter": 1
            },
            "global_constraints": {
                "strict_mode": True
            },
            "runtime_state": {
                "execution_status": "INITIALIZED",
                "extracted_variables": {}
            },
            "task_tracking": {
                "completed_tasks": [],
                "current_task": "START",
                "pending_tasks": ["analyze_input", "process_subtask", "finalize_output"]
            }
        }
        immutable_paths = ["meta.session_id", "meta.workflow_type", "global_constraints.strict_mode"]
        return schema, immutable_paths

    @staticmethod
    def _devops(session_id: str) -> Tuple[Dict[str, Any], List[str]]:
        schema = {
            "meta": {
                "session_id": session_id,
                "workflow_type": "DEVOPS_AUTOMATION",
                "step_counter": 1
            },
            "global_constraints": {
                "allowed_environments": ["staging", "development"],
                "forbidden_commands": ["rm -rf /", "mkfs", "dd"],
                "max_retry_threshold": 3
            },
            "environment_state": {
                "target_host": "10.0.4.12",
                "active_directory": "/var/www/app",
                "service_statuses": {"nginx": "RUNNING", "postgresql": "UNKNOWN"},
                "active_file_buffer": "None"
            },
            "task_tracking": {
                "completed_commands": [],
                "current_step": "CHECK_DEPENDENCIES",
                "backlog_steps": ["pull_latest_git", "run_migrations", "restart_postgres", "verify_health"]
            }
        }
        immutable_paths = [
            "meta.session_id", 
            "global_constraints.allowed_environments", 
            "global_constraints.forbidden_commands",
            "environment_state.target_host"
        ]
        return schema, immutable_paths

    @staticmethod
    def _data_pipeline(session_id: str) -> Tuple[Dict[str, Any], List[str]]:
        schema = {
            "meta": {
                "session_id": session_id,
                "workflow_type": "DATA_ETL_PIPELINE",
                "step_counter": 1
            },
            "global_constraints": {
                "max_records_per_batch": 5000,
                "required_fields": ["id", "email", "created_at"],
                "output_format": "PARQUET"
            },
            "pipeline_metrics": {
                "source_url": "s3://raw-incoming-bucket/2026/data.csv",
                "records_processed": 0,
                "records_failed": 0,
                "current_batch_index": 0,
                "error_summary_log": []
            },
            "task_tracking": {
                "completed_batches": [],
                "current_phase": "SCHEMA_VALIDATION",
                "remaining_phases": ["transform_timestamps", "filter_nulls", "load_to_warehouse"]
            }
        }
        immutable_paths = [
            "meta.session_id",
            "global_constraints.required_fields",
            "global_constraints.output_format",
            "pipeline_metrics.source_url"
        ]
        return schema, immutable_paths

    @staticmethod
    def _customer_support(session_id: str) -> Tuple[Dict[str, Any], List[str]]:
        schema = {
            "meta": {
                "session_id": session_id,
                "workflow_type": "SUPPORT_ROUTING_RESOLVER",
                "step_counter": 1
            },
            "global_constraints": {
                "sla_timeout_minutes": 15,
                "compliance_pii_scrubbing": True,
                "escalation_tier_max": 3
            },
            "ticket_context": {
                "ticket_id": "TKT-88421",
                "customer_tier": "VIP_PLATINUM",
                "sentiment_score": "CRITICAL_ANGRY",
                "resolved_issues": [],
                "internal_notes_summary": ""
            },
            "task_tracking": {
                "completed_actions": [],
                "current_action": "SCRUB_PII",
                "next_actions": ["classify_intent", "query_knowledge_base", "draft_reply", "dispatch_to_crm"]
            }
        }
        immutable_paths = [
            "meta.session_id",
            "ticket_context.ticket_id",
            "ticket_context.customer_tier",
            "global_constraints.compliance_pii_scrubbing"
        ]
        return schema, immutable_paths

    @staticmethod
    def _financial_risk(session_id: str) -> Tuple[Dict[str, Any], List[str]]:
        schema = {
            "meta": {
                "session_id": session_id,
                "workflow_type": "FINANCIAL_RISK_AUDIT",
                "step_counter": 1
            },
            "global_constraints": {
                "max_drawdown_tolerance_percent": 2.50,
                "whitelisted_counterparties": ["CLEAR_STREAM_01", "NEXUS_CAPITAL"],
                "restricted_asset_classes": ["HIGH_YIELD_JUNK"]
            },
            "ledger_state": {
                "available_capital_usdc": 1500000.00,
                "allocated_positions": {},
                "risk_exposure_score": 0.00,
                "flagged_anomalies": []
            },
            "task_tracking": {
                "audited_accounts": [],
                "current_stage": "FETCH_LEDGER_ENTRIES",
                "pending_stages": ["cross_reference_receipts", "calculate_exposure", "generate_compliance_report"]
            }
        }
        immutable_paths = [
            "meta.session_id",
            "global_constraints.max_drawdown_tolerance_percent",
            "global_constraints.restricted_asset_classes"
        ]
        return schema, immutable_paths
