-- 002_enable_rls_policies.sql
-- Enable Row Level Security and policies on sessions and chats tables

-- Sessions RLS
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Sessions Select" ON public.sessions
  FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "Sessions Insert" ON public.sessions
  FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "Sessions Update" ON public.sessions
  FOR UPDATE USING (auth.uid() = user_id);
CREATE POLICY "Sessions Delete" ON public.sessions
  FOR DELETE USING (auth.uid() = user_id);

-- Chats RLS
ALTER TABLE public.chats ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Chats Select" ON public.chats
  FOR SELECT USING (auth.uid() = user_id AND session_id IN (SELECT id FROM public.sessions WHERE user_id = auth.uid()));
CREATE POLICY "Chats Insert" ON public.chats
  FOR INSERT WITH CHECK (auth.uid() = user_id AND session_id IN (SELECT id FROM public.sessions WHERE user_id = auth.uid()));
