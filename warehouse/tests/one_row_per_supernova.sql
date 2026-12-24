select tns_name, count(*) as copies
from {{ ref('mart_object_history') }} where tns_name is not null
group by all having count(*) > 1
