(define (problem p3)
  (:domain campus-logistics)
  (:objects
    p1 p2 p3 p4 - package
    t1 t2 - truck
    a1 - airplane
    la1 la2 la3 - location
    lb1 lb2 lb3 - location
    ca cb - city
  )
  (:init
    (package p1) (package p2) (package p3) (package p4)
    (truck t1) (truck t2)
    (airplane a1)
    (city ca) (city cb)
    (in-city la1 ca) (in-city la2 ca) (in-city la3 ca)
    (in-city lb1 cb) (in-city lb2 cb) (in-city lb3 cb)
    (airport la3) (airport lb1)
    (at p1 la1) (at p2 la2) (at p3 lb2) (at p4 lb3)
    (at t1 la1) (at t2 lb1)
    (at a1 la3)
  )
  (:goal
    (and
      (at p1 lb3)
      (at p2 lb2)
      (at p3 la1)
      (at p4 la2)
    )
  )
)
