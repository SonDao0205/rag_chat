-- Bộ đếm thống kê theo ngày Việt Nam. Khóa chính (stat_date, metric) cho
-- phép upsert cộng dồn nguyên tử khi nhiều request ghi cùng lúc.

CREATE TABLE IF NOT EXISTS admin_stats_daily (
    stat_date date NOT NULL,
    metric text NOT NULL,
    value bigint NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (stat_date, metric)
);
