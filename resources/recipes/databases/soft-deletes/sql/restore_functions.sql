-- Restore helpers for the PostgreSQL soft-delete lab.
-- deletion_event_id groups the parent and the children deleted by the same cascade.

CREATE OR REPLACE FUNCTION soft_delete_user_tree(p_user_id BIGINT, p_actor TEXT)
RETURNS UUID
LANGUAGE plpgsql
AS $$
DECLARE
    v_event UUID := gen_random_uuid();
BEGIN
    UPDATE posts
       SET deleted_at = now(),
           deleted_by = p_actor,
           deletion_event_id = v_event
     WHERE user_id = p_user_id
       AND deleted_at IS NULL;

    UPDATE users
       SET deleted_at = now(),
           deleted_by = p_actor,
           deletion_event_id = v_event
     WHERE id = p_user_id
       AND deleted_at IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'user % is not active', p_user_id;
    END IF;

    RETURN v_event;
END;
$$;

CREATE OR REPLACE FUNCTION restore_user_tree(p_user_id BIGINT, p_deletion_event UUID)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_email VARCHAR(255);
    v_posts_restored INTEGER;
BEGIN
    SELECT email INTO v_email
      FROM users
     WHERE id = p_user_id;

    IF v_email IS NULL THEN
        RAISE EXCEPTION 'user % does not exist', p_user_id;
    END IF;

    IF EXISTS (
        SELECT 1
          FROM users
         WHERE email = v_email
           AND id <> p_user_id
           AND deleted_at IS NULL
    ) THEN
        RAISE EXCEPTION 'restore conflict: % is already active', v_email
            USING ERRCODE = '23505';
    END IF;

    UPDATE users
       SET deleted_at = NULL,
           deleted_by = NULL,
           deletion_event_id = NULL
     WHERE id = p_user_id
       AND deletion_event_id = p_deletion_event;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'user % does not belong to deletion event %', p_user_id, p_deletion_event;
    END IF;

    UPDATE posts
       SET deleted_at = NULL,
           deleted_by = NULL,
           deletion_event_id = NULL
     WHERE user_id = p_user_id
       AND deletion_event_id = p_deletion_event;

    GET DIAGNOSTICS v_posts_restored = ROW_COUNT;
    RETURN v_posts_restored;
END;
$$;
