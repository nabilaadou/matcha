-- migrate:up
ALTER TABLE users ADD COLUMN location_accuracy_m double precision;

-- migrate:down
ALTER TABLE users DROP COLUMN location_accuracy_m;
