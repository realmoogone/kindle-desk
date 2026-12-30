-- all drives, as delta-encoded points on a 1/2500 degree grid (about 40 m)
SET default_transaction_read_only=on;
SET statement_timeout='5min';
with p as (
  select drive_id, date, round(latitude*2500)::int la, round(longitude*2500)::int lo, coalesce(speed,0) sp
  from positions where drive_id is not null
), q as (
  select *, lag(la) over w pla, lag(lo) over w plo from p window w as (partition by drive_id order by date)
), r as (
  select drive_id, date, la, lo, sp from q where pla is null or la<>pla or lo<>plo
), s as (
  select drive_id, date, la, lo, sp, la - lag(la) over w dla, lo - lag(lo) over w dlo
  from r window w as (partition by drive_id order by date)
)
select json_object_agg(drive_id, pts) from (
  select drive_id, string_agg(coalesce(dla,la)||','||coalesce(dlo,lo)||','||least(sp/10,19), ';' order by date) pts
  from s group by drive_id
) x;
