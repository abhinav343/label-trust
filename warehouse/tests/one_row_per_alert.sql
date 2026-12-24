select object_id, mjd, count(*) as copies
from {{ ref('stg_alerts') }} group by all having count(*) > 1
