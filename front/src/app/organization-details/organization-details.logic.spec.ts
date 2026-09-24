import { convertToParamMap } from '@angular/router';
import { OrganizationDetailsComponent } from './organization-details.component';

// Tests de la logique du composant, instancié directement avec des doublures (spies)
const tick = () => new Promise(resolve => setTimeout(resolve, 0));

function setup(orgId: string | null) {
  const route = { snapshot: { paramMap: convertToParamMap(orgId === null ? {} : { orgId }) } };
  const orgService = jasmine.createSpyObj('OrganizationService', ['fetchById', 'save', 'deleteById']);
  const router = jasmine.createSpyObj('Router', ['navigate']);
  const component = new OrganizationDetailsComponent(route as any, {} as any, orgService, router);
  return { component, orgService, router };
}

describe('OrganizationDetailsComponent (logique)', () => {
  it('passe en mode création pour /organizations/new', () => {
    const { component, orgService } = setup('new');
    component.ngOnInit();
    expect(component.isNew).toBeTrue();
    expect(orgService.fetchById).not.toHaveBeenCalled();
  });

  it("charge l'organisation demandée", async () => {
    const { component, orgService } = setup('3');
    orgService.fetchById.and.resolveTo({ id: 3, name: 'Orion', persons: [] });
    component.ngOnInit();
    await tick();
    expect(orgService.fetchById).toHaveBeenCalledWith(3);
    expect(component.org.name).toBe('Orion');
    expect(component.isNew).toBeFalse();
  });

  it("n'appelle rien sans identifiant", () => {
    const { component, orgService } = setup(null);
    component.ngOnInit();
    expect(orgService.fetchById).not.toHaveBeenCalled();
  });

  it('redirige vers la nouvelle organisation après création', async () => {
    const { component, orgService, router } = setup('new');
    component.ngOnInit();
    component.org.name = 'Nova';
    orgService.save.and.resolveTo({ id: 9, name: 'Nova', persons: [] });
    component.saveOrg();
    await tick();
    expect(orgService.save).toHaveBeenCalled();
    expect(router.navigate).toHaveBeenCalledWith(['organizations', 9]);
  });

  it('reste sur la page après modification', async () => {
    const { component, orgService, router } = setup('3');
    orgService.save.and.resolveTo({ id: 3, name: 'Orion 2', persons: [] });
    component.saveOrg();
    await tick();
    expect(component.org.name).toBe('Orion 2');
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('supprime puis revient au tableau de bord', async () => {
    const { component, orgService, router } = setup('3');
    component.org.id = 3;
    orgService.deleteById.and.resolveTo();
    component.deleteOrg();
    await tick();
    expect(orgService.deleteById).toHaveBeenCalledWith(3);
    expect(router.navigate).toHaveBeenCalledWith(['']);
  });

  it('ne supprime rien sans identifiant', () => {
    const { component, orgService } = setup('new');
    component.deleteOrg();
    expect(orgService.deleteById).not.toHaveBeenCalled();
  });
});
