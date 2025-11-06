(define (domain campus-logistics)
  (:requirements :strips :typing)
  
  (:types
    location vehicle package city - object
    truck airplane - vehicle
  )
  
  (:predicates
    (at ?obj - object ?loc - location)
    (in ?pkg - package ?veh - vehicle)
    (in-city ?loc - location ?c - city)
    (airport ?loc - location)
    (package ?p - package)
    (truck ?t - truck)
    (airplane ?a - airplane)
    (loc ?l - location)
    (city ?c - city)
  )
  
  ;; Load package into truck at same location
  (:action load-truck
    :parameters (?pkg - package ?truck - truck ?loc - location)
    :precondition (and
      (at ?pkg ?loc)
      (at ?truck ?loc)
    )
    :effect (and
      (not (at ?pkg ?loc))
      (in ?pkg ?truck)
    )
  )
  
  ;; Unload package from truck
  (:action unload-truck
    :parameters (?pkg - package ?truck - truck ?loc - location)
    :precondition (and
      (in ?pkg ?truck)
      (at ?truck ?loc)
    )
    :effect (and
      (at ?pkg ?loc)
      (not (in ?pkg ?truck))
    )
  )
  
  ;; Drive truck between locations in same city
  (:action drive-truck
    :parameters (?truck - truck ?from - location ?to - location ?c - city)
    :precondition (and
      (at ?truck ?from)
      (in-city ?from ?c)
      (in-city ?to ?c)
    )
    :effect (and
      (not (at ?truck ?from))
      (at ?truck ?to)
    )
  )
  
  ;; Load package into airplane at airport
  (:action load-airplane
    :parameters (?pkg - package ?airplane - airplane ?loc - location)
    :precondition (and
      (at ?pkg ?loc)
      (at ?airplane ?loc)
      (airport ?loc)
    )
    :effect (and
      (not (at ?pkg ?loc))
      (in ?pkg ?airplane)
    )
  )
  
  ;; Unload package from airplane at airport
  (:action unload-airplane
    :parameters (?pkg - package ?airplane - airplane ?loc - location)
    :precondition (and
      (in ?pkg ?airplane)
      (at ?airplane ?loc)
      (airport ?loc)
    )
    :effect (and
      (at ?pkg ?loc)
      (not (in ?pkg ?airplane))
    )
  )
  
  ;; Fly airplane between airports
  (:action fly-airplane
    :parameters (?airplane - airplane ?from - location ?to - location)
    :precondition (and
      (at ?airplane ?from)
      (airport ?from)
      (airport ?to)
    )
    :effect (and
      (not (at ?airplane ?from))
      (at ?airplane ?to)
    )
  )
)