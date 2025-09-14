-- Migration: Create optimized session listing function
-- Run this in your Supabase SQL editor

CREATE OR REPLACE FUNCTION get_user_sessions_with_counts(p_user_id UUID, p_limit INTEGER DEFAULT 50)
RETURNS TABLE (
    session_id UUID,
    title TEXT,
    description TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    preview_url TEXT,
    preview_base64 TEXT,
    message_count BIGINT,
    container_id TEXT
) 
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    RETURN QUERY
    SELECT 
        s.id as session_id,
        s.title,
        s.description,
        s.created_at,
        s.updated_at,
        s.preview_url,
        s.preview_base64,
        COALESCE(c.message_count, 0) as message_count,
        COALESCE(s.latest_result->>'sandbox_id', 'unknown') as container_id
    FROM public.sessions s
    LEFT JOIN (
        SELECT chats.session_id, COUNT(*) as message_count
        FROM public.chats
        WHERE chats.user_id = p_user_id
        GROUP BY chats.session_id
    ) c ON s.id = c.session_id
    WHERE s.user_id = p_user_id
    ORDER BY s.updated_at DESC
    LIMIT p_limit;
END;
$$;

-- Grant execute permission to authenticated users
GRANT EXECUTE ON FUNCTION get_user_sessions_with_counts(UUID, INTEGER) TO authenticated;