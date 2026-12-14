import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState } from "@/components/common/states";
import { ServiceForm } from "@/components/services/ServiceForm";
import { Skeleton } from "@/components/ui/skeleton";
import { useService, useServiceMutations } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { useAuth } from "@/providers/AuthProvider";

const back = (to: string, label: string) => (
  <Link to={to} className="inline-flex items-center gap-1.5 text-xs text-muted hover:text-foreground">
    <ArrowLeft className="size-3.5" /> {label}
  </Link>
);

export function NewServicePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { create } = useServiceMutations();
  if (!user) return null;
  return (
    <>
      <PageHeader eyebrow={back("/services", "Meus serviços")} title="Novo serviço" description="Configure o endpoint que o PulseMonitor deve verificar." />
      <ServiceForm
        user={user}
        submitLabel="Cadastrar serviço"
        onCancel={() => navigate("/services")}
        onSubmit={async (payload) => {
          const service = await create.mutateAsync(payload);
          navigate(`/services/${service.id}`);
        }}
      />
    </>
  );
}

export function EditServicePage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const service = useService(id);
  const { update } = useServiceMutations();

  if (service.isError) return <ErrorState message={getErrorMessage(service.error)} />;
  if (!service.data || !user) return <Skeleton className="h-96" />;

  return (
    <>
      <PageHeader eyebrow={back(`/services/${id}`, service.data.name)} title="Editar serviço" description="Alterar a URL ou o método reinicia o status do serviço." />
      <ServiceForm
        key={service.data.id}
        service={service.data}
        user={user}
        submitLabel="Salvar alterações"
        onCancel={() => navigate(`/services/${id}`)}
        onSubmit={async (payload) => {
          await update.mutateAsync({ id, body: payload });
          navigate(`/services/${id}`);
        }}
      />
    </>
  );
}
