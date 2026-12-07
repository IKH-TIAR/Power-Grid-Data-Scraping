CREATE TABLE IF NOT EXISTS power_readings (
    reading_time        TIMESTAMPTZ PRIMARY KEY,
    generation_mw       NUMERIC,
    gas_mw              NUMERIC,
    liquid_fuel_mw      NUMERIC,
    coal_mw             NUMERIC,
    hydro_mw            NUMERIC,
    solar_mw            NUMERIC,
    wind_mw             NUMERIC,
    nuclear_mw          NUMERIC,
    india_bheramara_mw  NUMERIC,
    india_tripura_mw    NUMERIC,
    india_adani_mw      NUMERIC,
    nepal_mw            NUMERIC,
    remarks             TEXT,
    loaded_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER DATABASE warehouse SET timezone TO 'Asia/Dhaka';
