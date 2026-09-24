package com.openclassroom.devops.orion.microcrm;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

/** Vérifie la relation personne / organisation en base (HSQLDB en mémoire). */
@DataJpaTest
class OrganizationPersonIntegrationTest {

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void deletingAPersonDetachesItFromItsOrganizations() {
        Person ada = new Person("Ada", "Lovelace", "ada@example.net");
        Organization orion = new Organization();
        orion.setName("Orion");
        orion.addPerson(ada);
        entityManager.persist(orion); // la personne est persistée en cascade
        entityManager.flush();
        entityManager.clear();

        Person loaded = entityManager.find(Person.class, ada.getId());
        entityManager.remove(loaded); // déclenche le @PreRemove de Person
        entityManager.flush();
        entityManager.clear();

        Organization reloaded = entityManager.find(Organization.class, orion.getId());
        assertThat(reloaded.getPersons()).isEmpty();
        assertThat(reloaded.getCreatedAt()).isNotNull();
    }
}
