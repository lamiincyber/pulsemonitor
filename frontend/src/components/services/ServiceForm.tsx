import { zodResolver } from "@hookform/resolvers/zod";
import { Globe, Lock } from "lucide-react";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { getErrorMessage } from "@/lib/api";
import { serviceSchema, type ServiceFormInput, type ServiceFormOutput } from "@/lib/schemas";
import type { Service, ServicePayload, User } from "@/types/api";

const INTERVALS = [
  { value: "30", label: "30 segundos" },
  { value: "60", label: "1 minuto" },
  { value: "120", label: "2 minutos" },
  { value: "300", label: "5 minutos" },
  { value: "600", label: "10 minutos" },
  { value: "1800", label: "30 minutos" },
  { value: "3600", label: "1 hora" },
];

interface ServiceFormProps {
  service?: Service;
  user: User;
  submitLabel: string;
  onSubmit: (payload: ServicePayload) => Promise<unknown>;
  onCancel: () => void;
}

export function ServiceForm({ service, user, submitLabel, onSubmit, onCancel }: ServiceFormProps) {
  const [serverError, setServerError] = useState<string | null>(null);
  const interval = String(service?.interval_seconds ?? user.default_interval_seconds);
  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting },
  } = useForm<ServiceFormInput, unknown, ServiceFormOutput>({
    resolver: zodResolver(serviceSchema),
    defaultValues: {
      name: service?.name ?? "",
      url: service?.url ?? "",
      description: service?.description ?? "",
      http_method: service?.http_method ?? "GET",
      expected_status_code: service?.expected_status_code ? String(service.expected_status_code) : "",
      interval_seconds: interval,
      timeout_seconds: String(service?.timeout_seconds ?? user.default_timeout_seconds),
      is_active: service?.is_active ?? true,
      is_public: service?.is_public ?? false,
    },
  });

  const intervalOptions = INTERVALS.some((o) => o.value === interval)
    ? INTERVALS
    : [...INTERVALS, { value: interval, label: `${interval} segundos` }];

  const submit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      await onSubmit({
        ...values,
        description: values.description || null,
        expected_status_code: values.expected_status_code ? Number(values.expected_status_code) : null,
      });
    } catch (error) {
      setServerError(getErrorMessage(error));
    }
  });

  return (
    <form onSubmit={submit} noValidate className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <Card className="space-y-5 p-6">
        <div>
          <h2 className="text-sm font-semibold">Identificação</h2>
          <p className="text-xs text-muted">Como o serviço aparece no painel e na status page.</p>
        </div>
        <Field label="Nome do serviço" htmlFor="name" error={errors.name?.message}>
          <Input id="name" placeholder="API de Pagamentos" aria-invalid={!!errors.name} {...register("name")} />
        </Field>
        <Field label="URL" htmlFor="url" error={errors.url?.message} hint="Endpoint público. Endereços internos são bloqueados por segurança (SSRF).">
          <Input id="url" placeholder="https://api.exemplo.com/health" className="font-mono text-[13px]" aria-invalid={!!errors.url} {...register("url")} />
        </Field>
        <Field label="Descrição (opcional)" htmlFor="description" error={errors.description?.message}>
          <Textarea id="description" placeholder="O que este serviço faz e quem depende dele." {...register("description")} />
        </Field>

        <div className="border-t border-border pt-5">
          <h2 className="text-sm font-semibold">Verificação</h2>
          <p className="text-xs text-muted">Como e com que frequência o PulseMonitor vai testar o serviço.</p>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Método HTTP" htmlFor="http_method" hint="Apenas métodos seguros, sem efeitos colaterais.">
            <NativeSelect id="http_method" {...register("http_method")}>
              <option value="GET">GET</option>
              <option value="HEAD">HEAD</option>
              <option value="OPTIONS">OPTIONS</option>
            </NativeSelect>
          </Field>
          <Field label="Status esperado (opcional)" htmlFor="expected_status_code" error={errors.expected_status_code?.message} hint="Vazio = qualquer 2xx ou 3xx.">
            <Input id="expected_status_code" inputMode="numeric" placeholder="200" aria-invalid={!!errors.expected_status_code} {...register("expected_status_code")} />
          </Field>
          <Field label="Intervalo de monitoramento" htmlFor="interval_seconds" error={errors.interval_seconds?.message}>
            <NativeSelect id="interval_seconds" {...register("interval_seconds")}>
              {intervalOptions.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Timeout (segundos)" htmlFor="timeout_seconds" error={errors.timeout_seconds?.message}>
            <Input id="timeout_seconds" type="number" min={1} max={30} aria-invalid={!!errors.timeout_seconds} {...register("timeout_seconds")} />
          </Field>
        </div>
      </Card>

      <div className="space-y-4">
        <Card className="divide-y divide-border">
          <Controller
            control={control}
            name="is_active"
            render={({ field }) => (
              <label className="flex cursor-pointer items-start justify-between gap-4 p-5">
                <div>
                  <p className="text-sm font-medium">Monitoramento ativo</p>
                  <p className="mt-0.5 text-xs text-muted">Verificações automáticas no intervalo definido.</p>
                </div>
                <Switch checked={field.value} onCheckedChange={field.onChange} aria-label="Monitoramento ativo" />
              </label>
            )}
          />
          <Controller
            control={control}
            name="is_public"
            render={({ field }) => (
              <label className="flex cursor-pointer items-start justify-between gap-4 p-5">
                <div>
                  <p className="flex items-center gap-1.5 text-sm font-medium">
                    {field.value ? <Globe className="size-3.5 text-accent" /> : <Lock className="size-3.5 text-subtle" />}
                    Exibir na status page
                  </p>
                  <p className="mt-0.5 text-xs text-muted">Somente nome, status e disponibilidade ficam públicos. A URL nunca é exibida.</p>
                </div>
                <Switch checked={field.value} onCheckedChange={field.onChange} aria-label="Exibir na status page" />
              </label>
            )}
          />
        </Card>

        {serverError && (
          <div role="alert" className="rounded-lg border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger">
            {serverError}
          </div>
        )}

        <div className="flex gap-2">
          <Button type="button" variant="secondary" className="flex-1" onClick={onCancel}>
            Cancelar
          </Button>
          <Button type="submit" className="flex-1" loading={isSubmitting}>
            {submitLabel}
          </Button>
        </div>
      </div>
    </form>
  );
}
