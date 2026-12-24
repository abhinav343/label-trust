-- What each object really is, using everything known about it so far.
with facts as (
    select
        object_id,
        arg_max(tns_name, mjd) filter (where tns_name is not null) as tns_name,
        bool_or(tns_type like 'SN%' or tns_type like 'SLSN%') as is_supernova,
        bool_or(tns_type is not null) as is_confirmed,
        bool_or(substr(milliquas_type, 1, 1) in ('Q', 'A', 'B', 'K', 'N')) as is_quasar,
        bool_or(parallax_sigma > 5) as is_star,
        arg_min(ra, mjd) as ra,
        arg_min(dec, mjd) as dec
    from {{ ref('stg_alerts') }}
    group by object_id
)

select
    object_id,
    tns_name,
    case
        when is_supernova then 'supernova'
        when is_confirmed then 'other'
        when is_quasar then 'quasar'
        when is_star then 'star'
        else 'unknown'
    end as kind,
    ra,
    dec
from facts
