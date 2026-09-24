import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';

import { PersonService } from './person.service';
import { API_BASE_URL } from './config';

const tick = () => new Promise(resolve => setTimeout(resolve, 0));

describe('PersonService', () => {
  let service: PersonService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule]
    });
    service = TestBed.inject(PersonService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('fetchAll returns the embedded persons', async () => {
    const result = service.fetchAll();
    await tick();
    http.expectOne(`${API_BASE_URL}/persons`)
      .flush({ _embedded: { persons: [{ id: 1, firstName: 'Ada' }] } });

    expect((await result).length).toBe(1);
  });

  it('fetchById loads the person and its organizations', async () => {
    const result = service.fetchById(1);
    await tick();
    http.expectOne(`${API_BASE_URL}/persons/1`).flush({ id: 1, firstName: 'Ada' });
    await tick();
    http.expectOne(`${API_BASE_URL}/persons/1/organizations`)
      .flush({ _embedded: { organizations: [{ id: 7, name: 'Orion' }] } });

    const person = await result;
    expect(person.firstName).toBe('Ada');
    expect(person.organizations.length).toBe(1);
  });

  it('save creates a new person with POST', async () => {
    const person = { firstName: 'Ada', lastName: 'Lovelace', email: 'ada@example.net', phone: '', bio: '' } as any;
    const result = service.save(person);
    await tick();
    const post = http.expectOne(`${API_BASE_URL}/persons`);
    expect(post.request.method).toBe('POST');
    expect(post.request.body.email).toBe('ada@example.net');
    post.flush({ id: 4, ...person });
    await tick();
    http.expectOne(`${API_BASE_URL}/persons/4/organizations`).flush({ _embedded: { organizations: [] } });

    expect((await result).id).toBe(4);
  });

  it('save updates an existing person with PUT', async () => {
    const result = service.save({ id: 4, firstName: 'Ada', lastName: 'L.', email: 'ada@example.net' } as any);
    await tick();
    const put = http.expectOne(`${API_BASE_URL}/persons/4`);
    expect(put.request.method).toBe('PUT');
    put.flush({ id: 4, firstName: 'Ada', lastName: 'L.' });
    await tick();
    http.expectOne(`${API_BASE_URL}/persons/4/organizations`).flush({ _embedded: { organizations: [] } });

    expect((await result).lastName).toBe('L.');
  });

  it('deleteById sends a DELETE', async () => {
    const result = service.deleteById(4);
    await tick();
    const del = http.expectOne(`${API_BASE_URL}/persons/4`);
    expect(del.request.method).toBe('DELETE');
    del.flush(null);
    await result;
  });
});
