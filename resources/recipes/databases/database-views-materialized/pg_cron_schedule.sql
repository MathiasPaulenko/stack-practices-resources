-- PostgreSQL pg_cron extract. pg_cron must already be in shared_preload_libraries.

CREATE EXTENSION IF NOT EXISTS pg_cron;

SELECT cron.schedule(
    'refresh_daily_revenue_mat',
    '*/15 * * * *',
    $job$REFRESH MATERIALIZED VIEW CONCURRENTLY daily_revenue_mat$job$
);

SELECT jobid, jobname, schedule, command, active
FROM cron.job
WHERE jobname = 'refresh_daily_revenue_mat';

-- pg_cron records job outcome in cron.job_run_details. The lab also keeps its
-- own materialized_view_refresh_log so applications can show "data as of".
SELECT jobid, runid, status, return_message, start_time, end_time
FROM cron.job_run_details
ORDER BY runid DESC
LIMIT 10;
