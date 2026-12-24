-- One row each time an object's label changes from one labelled night to the next.
with pairs as (
    select
        object_id,
        night,
        night_number,
        lag(cats_class) over (partition by object_id order by night) as old_class,
        cats_class as new_class,
        version_changed
    from {{ ref('int_label_night') }}
)

select * from pairs where old_class is distinct from new_class and old_class is not null
