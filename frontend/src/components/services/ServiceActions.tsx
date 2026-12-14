import { EllipsisVertical, FlaskConical, Pause, Pencil, Play, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { DEMO_HINT } from "@/components/common/DemoBadge";
import { Button } from "@/components/ui/button";
import { AlertDialog, AlertDialogCancel, AlertDialogContent } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useServiceMutations } from "@/hooks/queries";
import type { Service } from "@/types/api";

export function DeleteServiceDialog({
  service,
  open,
  onOpenChange,
  onDeleted,
}: {
  service: Service;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onDeleted?: () => void;
}) {
  const { remove } = useServiceMutations();
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent
        title={`Excluir “${service.name}”?`}
        description="Todo o histórico de verificações, incidentes e métricas deste serviço será removido permanentemente. Esta ação não pode ser desfeita."
      >
        <AlertDialogCancel asChild>
          <Button variant="secondary">Cancelar</Button>
        </AlertDialogCancel>
        <Button
          variant="danger"
          loading={remove.isPending}
          onClick={() =>
            remove.mutate(service.id, {
              onSuccess: () => {
                onOpenChange(false);
                onDeleted?.();
              },
            })
          }
        >
          <Trash2 /> Excluir serviço
        </Button>
      </AlertDialogContent>
    </AlertDialog>
  );
}

export function ServiceActionsMenu({ service }: { service: Service }) {
  const navigate = useNavigate();
  const { pause, resume, check } = useServiceMutations();
  const [confirmOpen, setConfirmOpen] = useState(false);

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon-sm" aria-label={`Ações de ${service.name}`} onClick={(e) => e.stopPropagation()}>
            <EllipsisVertical />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" onClick={(e) => e.stopPropagation()}>
          {service.is_demo ? (
            <DropdownMenuItem disabled title={DEMO_HINT}>
              <FlaskConical /> Serviço demonstrativo (somente leitura)
            </DropdownMenuItem>
          ) : (
            <>
          <DropdownMenuItem onSelect={() => check.mutate(service.id)} disabled={check.isPending}>
            <RefreshCw /> Verificar agora
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => navigate(`/services/${service.id}/edit`)}>
            <Pencil /> Editar
          </DropdownMenuItem>
          {service.is_active ? (
            <DropdownMenuItem onSelect={() => pause.mutate(service.id)}>
              <Pause /> Pausar monitoramento
            </DropdownMenuItem>
          ) : (
            <DropdownMenuItem onSelect={() => resume.mutate(service.id)}>
              <Play /> Retomar monitoramento
            </DropdownMenuItem>
          )}
            </>
          )}
          <DropdownMenuSeparator />
          <DropdownMenuItem onSelect={() => setConfirmOpen(true)} className="text-danger data-[highlighted]:bg-danger/10 [&_svg]:text-danger">
            <Trash2 /> Excluir
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <DeleteServiceDialog service={service} open={confirmOpen} onOpenChange={setConfirmOpen} />
    </>
  );
}
