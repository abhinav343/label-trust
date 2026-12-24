-- One row per object and night that has a label: the last label of that night.
with last_of_night as (
    select *
    from {{ ref('stg_alerts') }}
    where cats_class is not null
    qualify row_number() over (partition by object_id, night order by mjd desc) = 1
)

select
    object_id,
    night,
    mjd,
    band,
    flux_njy,
    snr,
    science_version,
    cats_class,
    cats_score,
    snn_score,
    cats_class = 11 as is_sn_like,
    row_number() over w as night_number,
    night - first_value(night) over w as days_since_first,
    lag(science_version) over w is distinct from science_version
        and lag(science_version) over w is not null as version_changed
from last_of_night
window w as (partition by object_id order by night)
