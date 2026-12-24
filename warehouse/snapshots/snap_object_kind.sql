{% snapshot snap_object_kind %}
{{ config(
    target_schema='main', unique_key='object_id',
    strategy='check', check_cols=['kind', 'tns_name'],
) }}
-- Catalogues and confirmed types get updated. This keeps every earlier answer.
select object_id, kind, tns_name from {{ ref('dim_object') }}
{% endsnapshot %}
