import { z } from "zod";

const PRIVATE_HOST = /^(localhost|127\.|10\.|192\.168\.|169\.254\.|0\.0\.0\.0|\[?::1\]?$)|\.(local|internal|localhost)$/i;

export const passwordSchema = z
  .string()
  .min(8, "A senha deve ter pelo menos 8 caracteres.")
  .max(128, "Máximo de 128 caracteres.")
  .regex(/[A-Za-z]/, "Inclua pelo menos uma letra.")
  .regex(/\d/, "Inclua pelo menos um número.");

export const emailSchema = z.string().trim().min(1, "Informe seu e-mail.").pipe(z.email("E-mail inválido."));

export const serviceSchema = z
  .object({
    name: z.string().trim().min(2, "Mínimo de 2 caracteres.").max(120, "Máximo de 120 caracteres."),
    url: z
      .string()
      .trim()
      .min(1, "Informe a URL.")
      .refine((value) => {
        try {
          const url = new URL(value);
          return url.protocol === "http:" || url.protocol === "https:";
        } catch {
          return false;
        }
      }, "Informe uma URL válida começando com http:// ou https://.")
      .refine((value) => {
        try {
          return !PRIVATE_HOST.test(new URL(value).hostname);
        } catch {
          return true;
        }
      }, "Endereços locais ou privados não podem ser monitorados."),
    description: z.string().trim().max(500, "Máximo de 500 caracteres."),
    http_method: z.enum(["GET", "HEAD", "OPTIONS"]),
    expected_status_code: z
      .string()
      .trim()
      .refine((v) => v === "" || (/^\d{3}$/.test(v) && Number(v) >= 100 && Number(v) <= 599), "Código entre 100 e 599."),
    interval_seconds: z.coerce.number<string>().int().min(30, "Mínimo de 30 segundos.").max(86_400, "Máximo de 24 horas."),
    timeout_seconds: z.coerce.number<string>().int().min(1, "Mínimo de 1 segundo.").max(30, "Máximo de 30 segundos."),
    is_active: z.boolean(),
    is_public: z.boolean(),
  })
  .refine((data) => data.timeout_seconds < data.interval_seconds, {
    path: ["timeout_seconds"],
    message: "O timeout deve ser menor que o intervalo.",
  });

export type ServiceFormInput = z.input<typeof serviceSchema>;
export type ServiceFormOutput = z.output<typeof serviceSchema>;
