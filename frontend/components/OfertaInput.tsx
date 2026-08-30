"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type Modo = "texto" | "imagenes";

interface Props {
  modo: Modo;
  onModoChange: (m: Modo) => void;
  texto: string;
  onTextoChange: (t: string) => void;
  imagenes: File[];
  onImagenesChange: (f: File[]) => void;
  disabled?: boolean;
}

const TIPOS_OK = ["image/png", "image/jpeg", "image/webp", "image/gif"];

export function OfertaInput({
  modo,
  onModoChange,
  texto,
  onTextoChange,
  imagenes,
  onImagenesChange,
  disabled,
}: Props) {
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const [previews, setPreviews] = useState<string[]>([]);

  useEffect(() => {
    const urls = imagenes.map((f) => URL.createObjectURL(f));
    setPreviews(urls);
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [imagenes]);

  const agregarArchivos = useCallback(
    (files: FileList | null) => {
      if (!files) return;
      const nuevos = Array.from(files).filter((f) => TIPOS_OK.includes(f.type));
      if (nuevos.length === 0) return;
      onImagenesChange([...imagenes, ...nuevos]);
    },
    [imagenes, onImagenesChange]
  );

  function quitar(i: number) {
    onImagenesChange(imagenes.filter((_, idx) => idx !== i));
  }

  return (
    <div className="space-y-4">
      <div className="inline-flex rounded-lg border border-borde bg-surface p-1 font-mono text-xs">
        {(["texto", "imagenes"] as const).map((m) => (
          <button
            key={m}
            type="button"
            disabled={disabled}
            onClick={() => onModoChange(m)}
            className={`rounded-md px-3 py-1.5 transition-colors disabled:opacity-50 ${
              modo === m
                ? "bg-violeta text-white"
                : "text-texto-muted hover:text-texto"
            }`}
          >
            {m === "texto" ? "pegar texto" : "subir imágenes"}
          </button>
        ))}
      </div>

      {modo === "texto" ? (
        <textarea
          value={texto}
          onChange={(e) => onTextoChange(e.target.value)}
          disabled={disabled}
          rows={12}
          placeholder="Pegá acá el texto completo de la oferta laboral…"
          className="w-full resize-y rounded-xl border border-borde bg-surface p-4 text-sm leading-relaxed text-texto outline-none transition-colors placeholder:text-texto-muted focus:border-violeta disabled:opacity-50"
        />
      ) : (
        <div className="space-y-3">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              if (!disabled) setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              if (!disabled) agregarArchivos(e.dataTransfer.files);
            }}
            onClick={() => !disabled && inputRef.current?.click()}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
              dragging
                ? "border-violeta bg-surface-alt"
                : "border-borde bg-surface hover:border-violeta/60"
            } ${disabled ? "opacity-50" : ""}`}
          >
            <p className="text-sm text-texto">
              Arrastrá una o varias capturas de la oferta, o hacé clic para
              elegirlas
            </p>
            <p className="mt-1 font-mono text-xs text-texto-muted">
              PNG · JPEG · WEBP · GIF
            </p>
            <input
              ref={inputRef}
              type="file"
              accept={TIPOS_OK.join(",")}
              multiple
              hidden
              onChange={(e) => {
                agregarArchivos(e.target.files);
                e.target.value = "";
              }}
            />
          </div>

          {previews.length > 0 && (
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {previews.map((src, i) => (
                <li
                  key={src}
                  className="group relative overflow-hidden rounded-lg border border-borde bg-surface"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={src}
                    alt={imagenes[i]?.name ?? `imagen ${i + 1}`}
                    className="h-32 w-full object-cover"
                  />
                  <button
                    type="button"
                    onClick={() => quitar(i)}
                    disabled={disabled}
                    className="absolute right-1.5 top-1.5 rounded-md bg-black/60 px-2 py-0.5 font-mono text-xs text-white opacity-0 transition-opacity group-hover:opacity-100"
                  >
                    quitar
                  </button>
                  <p className="truncate px-2 py-1 font-mono text-[11px] text-texto-muted">
                    {imagenes[i]?.name}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
