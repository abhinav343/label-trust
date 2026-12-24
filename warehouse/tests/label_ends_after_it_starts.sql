select * from {{ ref('mart_object_history') }}
where end_night_number > nights
   or (first_is_sn_like and end_night_number < 2)
   or (outcome = 'still sn-like' and end_night_number is not null)
