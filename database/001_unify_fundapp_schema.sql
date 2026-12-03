-- ============================================================================
-- Migración 001: Unificación de esquema Web + Móvil para FundApp (Supabase)
-- Seguro e idempotente: no elimina tablas ni registros existentes.
-- Ejecutar en Supabase -> SQL Editor.
-- ============================================================================

-- 1. Alinear public.asistencias con los IDs enteros de usuarios y actividades
ALTER TABLE IF EXISTS public.asistencias
  ALTER COLUMN usuario_id DROP NOT NULL,
  ALTER COLUMN actividad_id DROP NOT NULL;

ALTER TABLE IF EXISTS public.asistencias
  ADD COLUMN IF NOT EXISTS usuarios_idusuarios INTEGER REFERENCES usuarios.usuarios(idusuarios) ON DELETE CASCADE,
  ADD COLUMN IF NOT EXISTS actividades_idactividades INTEGER REFERENCES voluntariado.actividades(idactividades) ON DELETE CASCADE,
  ADD COLUMN IF NOT EXISTS postulaciones_idpostulaciones INTEGER REFERENCES voluntariado.postulaciones(idpostulaciones) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS foto_evidencia_url TEXT;

CREATE INDEX IF NOT EXISTS idx_asistencias_usuarios_id
  ON public.asistencias(usuarios_idusuarios);

CREATE INDEX IF NOT EXISTS idx_asistencias_actividades_id
  ON public.asistencias(actividades_idactividades);

-- 2. Agregar columnas opcionales para geolocalización y app móvil en actividades
ALTER TABLE IF EXISTS voluntariado.actividades
  ADD COLUMN IF NOT EXISTS latitud NUMERIC(9, 6),
  ADD COLUMN IF NOT EXISTS longitud NUMERIC(9, 6),
  ADD COLUMN IF NOT EXISTS radio_permitido_metros INTEGER DEFAULT 100,
  ADD COLUMN IF NOT EXISTS categoria VARCHAR(100),
  ADD COLUMN IF NOT EXISTS imagen_url TEXT;
