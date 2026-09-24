import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';

import { OrganizationService } from './organization.service';
import { API_BASE_URL } from './config';

// Les méthodes du service sont async : on laisse passer un tour de boucle
// pour que la requête HTTP soit émise avant de la vérifier.
const tick = () => new Promise(resolve => setTimeout(resolve, 0));

describe('OrganizationService', () => {
  let service: OrganizationService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule]
    });
    service = TestBed.inject(OrganizationService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('fetchAll returns the embedded organizations', async () => {
    const result = service.fetchAll();
    await tick();
    http.expectOne(`${API_BASE_URL}/organizations`)
      .flush({ _embedded: { organizations: [{ id: 1, name: 'Orion' }] } });

    expect(await result).toEqual([{ id: 1, name: 'Orion' } as any]);
  });

  it('fetchById loads the organization and its persons', async () => {
    const result = service.fetchById(1);
    await tick();
    http.expectOne(`${API_BASE_URL}/organizations/1`).flush({ id: 1, name: 'Orion' });
    await tick();
    http.expectOne(`${API_BASE_URL}/organizations/1/persons`)
      .flush({ _embedded: { persons: [{ id: 5, firstName: 'Ada' }] } });

    const org = await result;
    expect(org.name).toBe('Orion');
    expect(org.persons.length).toBe(1);
  });

  it('save creates a new organization with POST', async () => {
    const result = service.save({ name: 'Nova' } as any);
    await tick();
    const post = http.expectOne(`${API_BASE_URL}/organizations`);
    expect(post.request.method).toBe('POST');
    expect(post.request.body).toEqual({ name: 'Nova' });
    post.flush({ id: 2, name: 'Nova' });
    await tick();
    http.expectOne(`${API_BASE_URL}/organizations/2/persons`).flush({ _embedded: { persons: [] } });

    expect((await result).id).toBe(2);
  });

  it('save updates an existing organization with PUT', async () => {
    const result = service.save({ id: 2, name: 'Nova 2' } as any);
    await tick();
    const put = http.expectOne(`${API_BASE_URL}/organizations/2`);
    expect(put.request.method).toBe('PUT');
    put.flush({ id: 2, name: 'Nova 2' });
    await tick();
    http.expectOne(`${API_BASE_URL}/organizations/2/persons`).flush({ _embedded: { persons: [] } });

    expect((await result).name).toBe('Nova 2');
  });

  it('deleteById sends a DELETE', async () => {
    const result = service.deleteById(3);
    await tick();
    const del = http.expectOne(`${API_BASE_URL}/organizations/3`);
    expect(del.request.method).toBe('DELETE');
    del.flush(null);
    await result;
  });

  it('addPerson links a person with a text/uri-list PUT', async () => {
    const result = service.addPerson(1, 5);
    await tick();
    const put = http.expectOne(`${API_BASE_URL}/organizations/1/persons`);
    expect(put.request.method).toBe('PUT');
    expect(put.request.body).toBe(`${API_BASE_URL}/persons/5`);
    expect(put.request.headers.get('Content-Type')).toBe('text/uri-list');
    put.flush(null);
    await result;
  });

  it('removePerson unlinks a person with a DELETE', async () => {
    const result = service.removePerson(1, 5);
    await tick();
    const del = http.expectOne(`${API_BASE_URL}/persons/5/organizations/1`);
    expect(del.request.method).toBe('DELETE');
    del.flush(null);
    await result;
  });
});
