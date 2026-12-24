-- One row per object that looked new when it was first labelled, and what became
-- of that first label.
with first_alert as (
    select * from {{ ref('stg_alerts') }}
    where cats_class is not null
    qualify row_number() over (partition by object_id order by mjd) = 1
),

one_id_each as (
    -- The same supernova can have several Rubin ids. Keep the one labelled first,
    -- before judging whether that label is usable.
    select f.*, o.kind, o.tns_name as name
    from first_alert as f
    inner join {{ ref('dim_object') }} as o using (object_id)
    qualify row_number() over (
        partition by coalesce(o.tns_name, f.object_id) order by f.mjd) = 1
),

usable as (
    select * from one_id_each
    where flux_njy > 0
        and science_version <> '{{ var("skip_version") }}'
        and kind in ('supernova', 'quasar', 'star')
),

ending as (
    select
        object_id,
        max(night_number) as nights,
        max(days_since_first) as days_followed,
        bool_or(is_sn_like) filter (where night_number = 1) as first_is_sn_like,
        min(night_number) filter (where not is_sn_like) as end_night_number,
        min(days_since_first) filter (where not is_sn_like) as end_days,
        arg_min(version_changed, night) filter (where not is_sn_like) as end_with_update
    from {{ ref('int_label_night') }}
    group by object_id
)

select
    u.object_id,
    u.kind,
    u.name as tns_name,
    u.mjd as first_mjd,
    u.ra,
    u.dec,
    u.band as first_band,
    31.4 - 2.5 * log10(u.flux_njy) as first_mag,
    u.science_version as first_version,
    e.nights,
    e.days_followed,
    e.first_is_sn_like,
    e.end_night_number,
    e.end_days,
    case
        when not e.first_is_sn_like then 'never sn-like'
        when e.end_night_number is null then 'still sn-like'
        when e.end_with_update then 'software update'
        else 'changed its mind'
    end as outcome
from usable as u
inner join ending as e using (object_id)
