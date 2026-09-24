import { convertToParamMap } from '@angular/router';
import { PersonDetailsComponent } from './person-details.component';

const tick = () => new Promise(resolve => setTimeout(resolve, 0));

function setup(personId: string | null) {
  const route = { snapshot: { paramMap: convertToParamMap(personId === null ? {} : { personId }) } };
  const personService = jasmine.createSpyObj('PersonService', ['fetchById', 'save', 'deleteById']);
  const orgService = jasmine.createSpyObj('OrganizationService', ['fetchAll', 'addPerson', 'removePerson']);
  orgService.fetchAll.and.resolveTo([{ id: 7, name: 'Orion' }]);
  const router = jasmine.createSpyObj('Router', ['navigate']);
  const component = new PersonDetailsComponent(route as any, personService, orgService, router);
  return { component, personService, orgService, router };
}

describe('PersonDetailsComponent (logique)', () => {
  it('charge la liste des organisations à la création du composant', async () => {
    const { component, orgService } = setup('new');
    await tick();
    expect(orgService.fetchAll).toHaveBeenCalled();
    expect(component.organizations.length).toBe(1);
  });

  it('passe en mode création pour /persons/new', () => {
    const { component, personService } = setup('new');
    component.ngOnInit();
    expect(component.isNew).toBeTrue();
    expect(personService.fetchById).not.toHaveBeenCalled();
  });

  it('charge la personne demandée', async () => {
    const { component, personService } = setup('5');
    personService.fetchById.and.resolveTo({ id: 5, firstName: 'Ada', organizations: [] });
    component.ngOnInit();
    await tick();
    expect(personService.fetchById).toHaveBeenCalledWith(5);
    expect(component.person.firstName).toBe('Ada');
    expect(component.isNew).toBeFalse();
  });

  it("n'appelle rien sans identifiant", () => {
    const { component, personService } = setup(null);
    component.ngOnInit();
    expect(personService.fetchById).not.toHaveBeenCalled();
  });

  it('redirige vers la nouvelle personne après création', async () => {
    const { component, personService, router } = setup('new');
    component.ngOnInit();
    personService.save.and.resolveTo({ id: 8, firstName: 'Grace', organizations: [] });
    component.savePerson();
    await tick();
    expect(router.navigate).toHaveBeenCalledWith(['persons', 8]);
  });

  it('reste sur la page après modification', async () => {
    const { component, personService, router } = setup('5');
    personService.save.and.resolveTo({ id: 5, firstName: 'Ada', organizations: [] });
    component.savePerson();
    await tick();
    expect(component.person.id).toBe(5);
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('supprime puis revient au tableau de bord', async () => {
    const { component, personService, router } = setup('5');
    component.person.id = 5;
    personService.deleteById.and.resolveTo();
    component.deletePerson();
    await tick();
    expect(personService.deleteById).toHaveBeenCalledWith(5);
    expect(router.navigate).toHaveBeenCalledWith(['']);
  });

  it('ne supprime rien sans identifiant', () => {
    const { component, personService } = setup('new');
    component.deletePerson();
    expect(personService.deleteById).not.toHaveBeenCalled();
  });

  it("ajoute l'organisation sélectionnée PUIS recharge la personne", async () => {
    const { component, personService, orgService } = setup('5');
    component.person.id = 5;
    component.selectedOrganization = { id: 7, name: 'Orion' } as any;
    const calls: string[] = [];
    orgService.addPerson.and.callFake(async () => { calls.push('addPerson'); });
    personService.fetchById.and.callFake(async () => {
      calls.push('fetchById');
      return { id: 5, firstName: 'Ada', organizations: [{ id: 7 }] };
    });

    await component.addSelectedOrganization();

    expect(orgService.addPerson).toHaveBeenCalledWith(7, 5);
    expect(calls).toEqual(['addPerson', 'fetchById']);
    expect(component.person.organizations.length).toBe(1);
  });

  it("n'ajoute rien sans organisation sélectionnée", async () => {
    const { component, orgService } = setup('5');
    component.person.id = 5;
    await component.addSelectedOrganization();
    expect(orgService.addPerson).not.toHaveBeenCalled();
  });

  it("retire l'organisation PUIS recharge la personne", async () => {
    const { component, personService, orgService } = setup('5');
    component.person.id = 5;
    const calls: string[] = [];
    orgService.removePerson.and.callFake(async () => { calls.push('removePerson'); });
    personService.fetchById.and.callFake(async () => {
      calls.push('fetchById');
      return { id: 5, firstName: 'Ada', organizations: [] };
    });

    await component.removeOrganization({ id: 7, name: 'Orion' } as any);

    expect(orgService.removePerson).toHaveBeenCalledWith(7, 5);
    expect(calls).toEqual(['removePerson', 'fetchById']);
  });

  it('ne retire rien pour une personne pas encore enregistrée', async () => {
    const { component, orgService, personService } = setup('new');
    await component.removeOrganization({ id: 7, name: 'Orion' } as any);
    await component.refresh();
    expect(orgService.removePerson).not.toHaveBeenCalled();
    expect(personService.fetchById).not.toHaveBeenCalled();
  });
});
