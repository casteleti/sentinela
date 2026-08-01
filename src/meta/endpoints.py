"""Constantes de endpoint da Graph API (docs/02-mcp-tools-spec.md §2.0).

META_API_VERSION fixado em v25.0 e verificado por busca em 2026-07-31 (doc 02 §2.0).
Reconfirmar no changelog oficial no dia 1 real do desenvolvimento — ver
scripts/smoke_readonly.py, que testa se a versão configurada ainda responde.
"""
import os

META_API_VERSION = os.environ.get("META_API_VERSION", "v25.0")
BASE_URL = f"https://graph.facebook.com/{META_API_VERSION}"

FIELDS_ACCOUNT = "name,account_status,currency,timezone_name,spend_cap,amount_spent,min_daily_budget"
# `business` removido (2026-08-01): exige business_management, permissao que o
# token nao tem por escolha deliberada (doc 07 §7.2 — testar sem business_management
# primeiro); campo nunca foi consumido por normalize.py/analysis, so causava falha
# dura em get_account_overview para tokens so-ads_read (confirmado ao vivo).

FIELDS_CAMPAIGN = (
    "id,name,objective,status,effective_status,buying_type,daily_budget,lifetime_budget,"
    "bid_strategy,special_ad_categories,start_time,stop_time,created_time,updated_time"
)

FIELDS_ADSET = (
    "id,name,campaign_id,status,effective_status,daily_budget,lifetime_budget,bid_strategy,"
    "bid_amount,billing_event,optimization_goal,targeting,promoted_object,attribution_spec,"
    "start_time,end_time,learning_stage_info"
)

FIELDS_AD = (
    "id,name,adset_id,campaign_id,status,effective_status,creative{id},"
    "preview_shareable_link,created_time,updated_time"
)

FIELDS_CREATIVE = (
    "id,name,title,body,object_story_spec,asset_feed_spec,url_tags,link_url,"
    "call_to_action_type,thumbnail_url"
)

FIELDS_AUDIENCE = (
    "id,name,subtype,approximate_count_lower_bound,approximate_count_upper_bound,"
    "delivery_status,operation_status,lookalike_spec,retention_days,time_updated"
)

FIELDS_INSIGHTS = (
    "campaign_id,adset_id,ad_id,"
    "spend,impressions,reach,frequency,clicks,ctr,cpc,cpm,inline_link_clicks,"
    "inline_link_click_ctr,actions,action_values,cost_per_action_type,purchase_roas,"
    "date_start,date_stop"
)
# A Graph API so inclui o id de uma entidade na resposta de /insights se ele for
# pedido explicitamente em `fields` — nao vem "de graca" so por causa do `level`
# (verificado por chamada real em 2026-08-01; sem isso, o normalizador cai no
# fallback ad_account_id e corrompe a granularidade por entidade, doc 10 risco #4-adjacente).
