select object_id, night, count(*) as copies
from {{ ref('int_label_night') }} group by all having count(*) > 1
