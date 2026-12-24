-- One row per alert, with the night it belongs to. A night runs from noon to
-- noon UTC, so that one observing night in Chile is never split in two.
select
    object_id,
    mjd,
    cast(floor(mjd - 0.5) as integer) as night,
    ra,
    dec,
    band,
    flux_njy,
    snr,
    reliability,
    science_version,
    cast(cats_class as integer) as cats_class,
    cats_score,
    snn_score,
    split_part(tns_fullname, ' ', 2) as tns_name,
    tns_type,
    milliquas_type,
    parallax / nullif(parallax_error, 0) as parallax_sigma
from read_parquet('{{ var("store") }}/alerts/part-*.parquet')
