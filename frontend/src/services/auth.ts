import { supabase } from './supabase';

/**
 * Sign in with email and password via Supabase Auth
 */
export async function loginWithEmail(email: string, password: string) {
  const { data, error } = await supabase.auth.signInWithPassword({ email, password });
  if (error) throw error;
  return data;
}

/**
 * Register a new user with email and password via Supabase Auth
 */
export async function registerWithEmail(email: string, password: string) {
  const { data, error } = await supabase.auth.signUp({ email, password });
  if (error) throw error;
  return data;
}

/**
 * Initiate OAuth sign in with Azure via Supabase Auth
 */
export async function loginWithAzure() {
  const { data, error } = await supabase.auth.signInWithOAuth({ provider: 'azure' });
  if (error) throw error;
  // Redirect to the OAuth URL
  if (data.url) {
    window.location.href = data.url;
  }
}

/**
 * Sign out the current user
 */
export async function signOut() {
  const { error } = await supabase.auth.signOut();
  if (error) throw error;
}
