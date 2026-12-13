from django.db import migrations

SQL="""
CREATE FUNCTION sis_audit_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'Audit records are append only' USING ERRCODE='23514';
END $$;
CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON sis_audit
FOR EACH ROW EXECUTE FUNCTION sis_audit_guard();

CREATE FUNCTION sis_validate_result() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
 member sis_enrollment%ROWTYPE;
 test sis_assessment%ROWTYPE;
BEGIN
 SELECT * INTO STRICT member FROM sis_enrollment WHERE id=NEW.enrollment_id FOR UPDATE;
 IF TG_TABLE_NAME='sis_score' THEN
  SELECT * INTO STRICT test FROM sis_assessment WHERE id=NEW.assessment_id;
  IF test.group_id<>member.group_id OR test.day NOT BETWEEN member.starts AND member.ends OR NEW.points>test.maximum THEN
    RAISE EXCEPTION 'Invalid score' USING ERRCODE='23514';
  END IF;
 ELSIF NEW.day NOT BETWEEN member.starts AND member.ends THEN
  RAISE EXCEPTION 'Invalid attendance date' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER score_check BEFORE INSERT OR UPDATE ON sis_score FOR EACH ROW EXECUTE FUNCTION sis_validate_result();
CREATE TRIGGER attendance_check BEFORE INSERT OR UPDATE ON sis_attendance FOR EACH ROW EXECUTE FUNCTION sis_validate_result();

CREATE FUNCTION sis_validate_period() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM sis_group WHERE id=NEW.group_id AND starts<=NEW.starts AND ends>=NEW.ends AND NOT closed)
 OR EXISTS(SELECT 1 FROM sis_attendance WHERE enrollment_id=NEW.id AND day NOT BETWEEN NEW.starts AND NEW.ends)
 OR EXISTS(SELECT 1 FROM sis_score s JOIN sis_assessment a ON a.id=s.assessment_id WHERE s.enrollment_id=NEW.id AND a.day NOT BETWEEN NEW.starts AND NEW.ends)
 THEN RAISE EXCEPTION 'Invalid period' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER period_check BEFORE INSERT OR UPDATE ON sis_enrollment FOR EACH ROW EXECUTE FUNCTION sis_validate_period();
"""
class Migration(migrations.Migration):
 dependencies=[("sis","0001_initial")]
 operations=[migrations.RunSQL(SQL,"DROP FUNCTION sis_validate_period(), sis_validate_result(), sis_audit_guard() CASCADE;")]
