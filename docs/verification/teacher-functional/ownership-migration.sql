BEGIN;

-- Running upgrade 1f65f78845a9 -> 4b72c8d901ef

ALTER TABLE academic_years ADD COLUMN created_by_id UUID;

ALTER TABLE academic_years ADD CONSTRAINT fk_academic_years_created_by_id_users FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE RESTRICT;

CREATE INDEX ix_academic_years_created_by_id ON academic_years (created_by_id);

ALTER TABLE semesters ADD COLUMN created_by_id UUID;

ALTER TABLE semesters ADD CONSTRAINT fk_semesters_created_by_id_users FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE RESTRICT;

CREATE INDEX ix_semesters_created_by_id ON semesters (created_by_id);

ALTER TABLE classes ADD COLUMN created_by_id UUID;

ALTER TABLE classes ADD CONSTRAINT fk_classes_created_by_id_users FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE RESTRICT;

CREATE INDEX ix_classes_created_by_id ON classes (created_by_id);

ALTER TABLE subjects ADD COLUMN created_by_id UUID;

ALTER TABLE subjects ADD CONSTRAINT fk_subjects_created_by_id_users FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE RESTRICT;

CREATE INDEX ix_subjects_created_by_id ON subjects (created_by_id);

CREATE UNIQUE INDEX uq_academic_years_legacy_name ON academic_years (name) WHERE created_by_id IS NULL;

ALTER TABLE academic_years DROP CONSTRAINT uq_academic_years_name;

ALTER TABLE academic_years ADD CONSTRAINT uq_academic_years_created_by_id_name UNIQUE (created_by_id, name);

CREATE UNIQUE INDEX uq_subjects_legacy_name ON subjects (name) WHERE created_by_id IS NULL;

ALTER TABLE subjects DROP CONSTRAINT uq_subjects_name;

ALTER TABLE subjects ADD CONSTRAINT uq_subjects_created_by_id_name UNIQUE (created_by_id, name);

UPDATE alembic_version SET version_num='4b72c8d901ef' WHERE alembic_version.version_num = '1f65f78845a9';

COMMIT;

