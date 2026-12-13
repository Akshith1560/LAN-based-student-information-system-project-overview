-- Run as the migration owner after creating the sis_runtime login separately.
GRANT CONNECT ON DATABASE sis TO sis_runtime;
GRANT USAGE ON SCHEMA public TO sis_runtime;
GRANT SELECT, INSERT, UPDATE ON sis_staff, sis_student, sis_group, sis_enrollment, sis_attendance, sis_assessment, sis_score TO sis_runtime;
GRANT SELECT, INSERT ON sis_audit TO sis_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON sis_session, sis_bucket TO sis_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO sis_runtime;
