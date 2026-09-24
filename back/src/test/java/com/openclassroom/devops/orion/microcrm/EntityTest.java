package com.openclassroom.devops.orion.microcrm;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

/** Tests unitaires des entités (sans Spring). */
class EntityTest {

    @Test
    void personExposesAllItsFields() {
        Person person = new Person("Ada", "Lovelace", "ada@example.net");
        person.setPhone("+33 1 23 45 67 89");
        person.setBio("Première programmeuse");

        assertThat(person.getId()).isZero();
        assertThat(person.getFirstName()).isEqualTo("Ada");
        assertThat(person.getLastName()).isEqualTo("Lovelace");
        assertThat(person.getEmail()).isEqualTo("ada@example.net");
        assertThat(person.getPhone()).isEqualTo("+33 1 23 45 67 89");
        assertThat(person.getBio()).isEqualTo("Première programmeuse");
        assertThat(person.getCreatedAt()).isNull();
        assertThat(person.getUpdatedAt()).isNull();
    }

    @Test
    void personSettersReplaceValues() {
        Person person = new Person();
        person.setFirstName("Grace");
        person.setLastName("Hopper");
        person.setEmail("grace@example.net");

        assertThat(person.getFirstName()).isEqualTo("Grace");
        assertThat(person.getLastName()).isEqualTo("Hopper");
        assertThat(person.getEmail()).isEqualTo("grace@example.net");
    }

    @Test
    void organizationAddsAndRemovesPersons() {
        Organization org = new Organization();
        org.setName("Orion");
        Person ada = new Person("Ada", "Lovelace", "ada@example.net");

        assertThat(org.addPerson(ada)).containsExactly(ada);
        assertThat(org.removePerson(ada)).isEmpty();
        assertThat(org.getName()).isEqualTo("Orion");
        assertThat(org.getId()).isZero();
        assertThat(org.getCreatedAt()).isNull();
        assertThat(org.getUpdatedAt()).isNull();
    }

    @Test
    void organizationRemoveOnEmptyListIsSafe() {
        Organization org = new Organization();

        assertThat(org.getPersons()).isNull();
        assertThat(org.removePerson(new Person())).isEmpty();
    }

    @Test
    void organizationPersonsCanBeReplaced() {
        Organization org = new Organization();
        List<Person> persons = new ArrayList<>(List.of(new Person(), new Person()));

        org.setPersons(persons);

        assertThat(org.getPersons()).hasSize(2);
    }
}
